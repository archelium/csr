"""Every sound on or off: one choice for CSR and every Kestrel, what a browser had before, the panel in Settings, somebody new in the party."""
import json
import re
import subprocess
import tempfile
import threading
import time
import unittest
from unittest import mock

import sc_csr_sounds
import sc_livelog
import sc_slate_snd
import sc_sound
import sc_sounds as S
import sc_stats
from tests.test_csr_bp import NODE
from tests.test_livelog import ml

NOW = 1780000000.0


def go(*bodies, cfg=None):
    """The config after these switches."""
    cfg = dict(cfg or {})
    for b in bodies:
        new, err = S.change(cfg, b)
        assert not err, err
        if new:
            cfg = dict(cfg, sounds=json.loads(json.dumps(new)))
    return cfg


def pub(cfg):
    return S.public(S.clean(cfg))


class Choice(unittest.TestCase):
    def test_every_cue_has_one_switch(self):
        cues = [c for g in S.GROUPS for s in g[3] for c in s[3]]
        self.assertEqual(sorted(cues), sorted(sc_sound.CUES))
        self.assertEqual(len(set(cues)), len(cues))

    def test_as_it_comes(self):
        p = pub({})
        self.assertEqual((p["on"], p["vol"], p["out"]), (True, 100, "tab"))
        self.assertEqual(p["off"], ["h10", "h100", "h20", "h30", "h50", "joined"])
        self.assertEqual(p["groups"]["squad"], [True, 5, 6])

    def test_a_group_comes_back_as_it_was(self):
        cfg = go({"sound": "find", "on": False}, {"group": "squad", "on": False})
        self.assertLessEqual({"share", "order", "party"}, set(pub(cfg)["off"]))
        self.assertEqual(pub(go({"group": "squad", "on": True}, cfg=cfg))["groups"]["squad"], [True, 4, 6])

    def test_a_group_with_nothing_on(self):
        cfg = go(*({"sound": k, "on": False} for k in ("ready", "arrive")))
        self.assertEqual(pub(cfg)["groups"]["quantum"], [True, 0, 2])
        self.assertEqual(pub(go({"group": "quantum", "on": True}, cfg=cfg))["groups"]["quantum"], [True, 2, 2])

    def test_all_off_keeps_everything_and_new_sounds_stay_silent(self):
        cfg = go({"sound": "gear", "on": False}, {"on": False})
        self.assertEqual(sorted(pub(cfg)["off"]), sorted(sc_sound.CUES))
        self.assertEqual(pub(go({"on": True}, cfg=cfg))["off"], ["gear", "h10", "h100", "h20", "h30", "h50", "joined"])

    def test_missile_lock_is_one_switch(self):
        self.assertLessEqual({"misl", "misl2"}, set(pub(go({"sound": "misl", "on": False}))["off"]))

    def test_refused(self):
        for b in (None, [], {}, {"on": 1}, {"group": "x", "on": True}, {"sound": "x", "on": True}, {"sound": "pull"}, {"vol": "loud"}, {"out": "moon"}):
            self.assertEqual(S.change({}, b)[0], None, b)
            self.assertTrue(S.change({}, b)[1], b)
        self.assertEqual([pub(go({"vol": v}))["vol"] for v in (3, 55, 400)], [10, 55, 100])

    def test_damaged_config(self):
        for bad in (5, [], {"on": "x", "vol": "a", "out": 3, "groups": [1], "set": {"pull": "no", "zz": False}}, {"vol": True}):
            self.assertEqual(pub({"sounds": bad}), pub({}), bad)


class Before(unittest.TestCase):
    OFF, GROUND = {"mode": "off", "out": "dev", "vol": 60, "hgt": False}, {"mode": "ground", "out": "pc", "vol": 40, "hgt": False}

    def test_off_stays_off(self):
        self.assertFalse(pub(go({"old": self.OFF}))["on"])

    def test_only_the_heights(self):
        p = pub(go({"old": dict(self.OFF, hgt=True)}))
        self.assertTrue(p["on"])
        self.assertEqual([g for g, q in p["groups"].items() if q[0]], ["heights", "ranks"])

    def test_ground_and_all(self):
        p = pub(go({"old": self.GROUND}))
        self.assertEqual(([g for g, q in p["groups"].items() if q[0]], p["vol"], p["out"]), (["flight", "ranks"], 40, "pc"))
        p = pub(go({"old": {"mode": "all", "vol": 70, "hgt": True}}))
        self.assertEqual((p["off"], p["vol"], p["out"]), (["joined"], 70, "tab"))

    def test_a_second_tablet(self):
        self.assertFalse(pub(go({"old": {"mode": "all", "vol": 70}}, {"old": self.OFF}))["on"])        # one was silent: all are
        self.assertFalse(pub(go({"old": self.OFF}, {"old": {"mode": "all"}}))["on"])
        self.assertEqual(pub(go({"old": {"mode": "all", "vol": 70}}, {"old": self.GROUND}))["vol"], 70)

    def test_never_over_a_new_choice(self):
        cfg = go({"old": self.OFF}, {"on": True})
        self.assertTrue(pub(go({"old": self.OFF}, cfg=cfg))["on"])
        self.assertEqual(go({"old": "x"}), {})

    def test_the_switch_of_the_rank_window(self):
        self.assertFalse(pub({"rank_tone": False})["groups"]["ranks"][0])
        self.assertTrue(pub(go({"group": "ranks", "on": True}, cfg={"rank_tone": False}))["groups"]["ranks"][0])


class OnThePC(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for p in (mock.patch.object(sc_stats, "_APP_DIR", d.name), mock.patch.object(sc_stats, "_HEARS_AT", [-1e9]),
                  mock.patch.object(sc_stats, "_TONE", {"key": 0, "cue": None, "t": -1e9})):
            p.start()
            self.addCleanup(p.stop)

    def test_kept_beside_the_other_settings(self):
        sc_stats.update_config(other=1)
        got = sc_stats.sounds_do({"sound": "pull", "on": False})
        self.assertIn("pull", got["sounds"]["off"])
        self.assertEqual(sc_stats.load_config()["other"], 1)
        self.assertIn("pull", sc_stats.sounds_live()["off"])            # what the other tablet gets with its next poll
        self.assertFalse(sc_stats.sounds_do({"sound": "x", "on": False})["ok"])

    def test_saved_while_kestrels_ask(self):
        """2026-12-30: UNMUTE wasn't saved, a poll had the file open."""
        stop, sc_stats_on = threading.Event(), []
        T = [threading.Thread(target=lambda: [sc_stats.sounds_live() for _ in iter(stop.is_set, True)]) for _ in range(3)]
        for t in T:
            t.start()
        try:
            for k in range(60):
                sc_stats_on.append(sc_stats.sounds_do({"on": bool(k % 2)}).get("sounds", {}).get("on"))
        finally:
            stop.set()
            for t in T:
                t.join()
        self.assertEqual(sc_stats_on, [False, True] * 30)

    def test_a_save_waits_for_a_reader(self):
        real, n = sc_stats.os.replace, []

        def busy(a, b):
            n.append(1)
            if len(n) < 3:
                raise PermissionError(13, "busy")
            real(a, b)
        with mock.patch.object(sc_stats.os, "replace", busy):
            self.assertTrue(sc_stats.save_config({"x": 1}))
        self.assertEqual(sc_stats.load_config(), {"x": 1})

    def tone(self, *b, tablet=False):
        for x in b:
            self.assertTrue(sc_stats.sounds_do(x)["ok"])
        if tablet:
            sc_stats._HEARS_AT[0] = time.monotonic()
        with mock.patch.object(sc_sound, "play") as p:
            sc_stats._rank_tone("read")
        return [(c.args[0]["cue"], c.args[0]["vol"]) for c in p.call_args_list], (sc_stats.sounds_live().get("tone") or {}).get("cue")

    def test_rank_tones_follow_volume_and_place(self):
        self.assertEqual(self.tone({"vol": 40}), ([("rk_read", 40)], None))             # no tablet there: the PC
        self.assertEqual(self.tone(tablet=True), ([], "rk_read"))
        self.assertEqual(self.tone({"out": "both"}, tablet=True), ([("rk_read", 40)], "rk_read"))
        sc_stats._TONE["t"] = -1e9
        self.assertEqual(self.tone({"out": "pc"}, tablet=True), ([("rk_read", 40)], None))
        self.assertEqual(self.tone({"sound": "rk_read", "on": False}), ([], None))
        self.assertEqual(self.tone({"sound": "rk_read", "on": True}, {"on": False}), ([], None))

    def test_the_rank_window_says_when_all_is_off(self):
        self.assertEqual((sc_stats.ranks_state()["tone"], sc_stats.ranks_state()["sounds"]), (True, True))
        sc_stats.sounds_do({"on": False})
        self.assertEqual((sc_stats.ranks_state()["tone"], sc_stats.ranks_state()["sounds"]), (False, False))


class SomebodyNew(unittest.TestCase):
    def setUp(self):
        self.s = sc_livelog.LogState()
        self.s._st["me"] = "Pilot_Me"

    def feed(self, title, body, t):
        for line in ml(title, body):
            self.s.feed(line, NOW + t)

    def new(self):
        return (self.s.state()["party"].get("new") or {}).get("who")

    def test_only_somebody_new(self):
        self.s._phase = ("in", NOW)
        self.feed("You have created", "party", 1)
        self.feed("New Member Joined", "Pilot_A has joined the party.", 5)
        self.assertIsNone(self.new())                                   # the server was just joined
        self.feed("New Member Joined", "Pilot_B has joined the party.", 60)
        self.assertEqual(self.new(), "Pilot_B")
        self.feed("New Member Joined", "Pilot_C has joined the party.", 62)
        self.assertEqual(self.new(), "Pilot_B")                         # at once: one sound
        self.feed("Member Left", "Pilot_A has left the party.", 70)
        self.feed("New Member Joined", "Pilot_A has joined the party.", 80)
        self.assertEqual(self.new(), "Pilot_B")                         # was here before
        self.feed("New Member Joined", "Pilot_Me has joined the party.", 90)
        self.assertEqual(self.new(), "Pilot_B")
        self.feed("New Member Joined", "Pilot_D has joined the party.", 100)
        self.assertEqual(self.new(), "Pilot_D")
        self.feed("You have left the party.", "", 110)
        self.assertIsNone(self.new())

    def test_not_when_you_join_and_not_in_the_menu(self):
        self.feed("New Member Joined", "Pilot_A has joined the party.", 5)
        self.assertIsNone(self.new())
        self.s._phase = ("in", NOW)
        self.feed("You have joined", "party", 100)
        self.feed("New Member Joined", "Pilot_B has joined the party.", 101)
        self.assertIsNone(self.new())
        self.feed("New Member Joined", "Pilot_C has joined the party.", 130)
        self.assertEqual(self.new(), "Pilot_C")

    def test_an_old_log_is_old(self):
        self.s._phase = ("in", NOW)
        self.feed("New Member Joined", "Pilot_B has joined the party.", 60)
        self.assertEqual(sc_livelog.share_ages(self.s.state(), NOW + 3660)["party"]["new"]["age"], 3600)     # Kestrel plays up to 6 s


@unittest.skipUnless(NODE, "node not installed")
class Kestrel(unittest.TestCase):
    """The page's own code with a made-up PC."""

    def js(self, body, old=None):
        js = sc_slate_snd.SND_JS
        js = js[:js.index("setInterval(sndTick")]
        code = ("const module={exports:{}};let LS={k7snd:%s},SENT=[],ANS={ok:true,sounds:null},T=1000;const localStorage={getItem:k=>LS[k]||null,setItem:(k,v)=>{LS[k]=v}},performance={now:()=>T},document={hidden:false},phone=false,"
                "$=()=>null,api=x=>x,window={},PLAY=[];const fetch=(u,o)=>{if(o&&o.body)SENT.push([u.split('/').pop(),JSON.parse(o.body)]);return Promise.resolve({ok:true,json:()=>Promise.resolve(ANS)})};"
                "let MODEL={live:true,log:{},flight:{},ann:{}},K2={},seat='foot',combat=null,STATE={},PEND={},SHR={},WA={S:{}},LOUD=false;const offQuiet=()=>false,VK=()=>'space',groundH=x=>x,qtReady=()=>null,shareCue=()=>'k1',waLoud=()=>LOUD,NOSH=()=>true,holoNavOff=()=>false,k2GenOff=()=>false,k2Shield=()=>null,sndPop=()=>{},sndBtn=()=>{};"
                % json.dumps(json.dumps(old) if old else None)) + sc_slate_snd.SND_MODEL_JS + js + ("const P=o=>Object.assign(%s,o);const tick=()=>{T+=100;sndTick()};const plays=()=>SENT.filter(x=>x[0]==='sound').map(x=>x[1].cue);(async()=>{const wait=()=>new Promise(r=>setTimeout(r,5));SND.ctx={state:'running',resume:()=>Promise.resolve()};" % json.dumps(pub({"sounds": {"out": "pc"}}))) + body + "})().then(r=>{process.stdout.write(JSON.stringify(r));process.exit(0)}).catch(e=>{console.error(e);process.exit(1)})"
        r = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        return json.loads(r.stdout)

    def test_a_silent_browser_stays_silent_until_the_pc_knows(self):
        got = self.js("K2.lw='pull';tick();const a=plays();ANS.sounds=P({on:false});sndSync(P({}));tick();await wait();tick();const b=plays();sndSync(P({on:false}));return [a,b,SENT.map(x=>x[0]),SENT[0][1],JSON.parse(LS.k7snd).moved,SND.on]",
                      {"mode": "off", "out": "dev", "vol": 50, "hgt": False})
        self.assertEqual(got, [[], [], ["sounds"], {"old": {"mode": "off", "out": "dev", "vol": 50, "hgt": False}}, 1, False])

    def test_what_is_off_does_not_hold_back_the_next(self):
        self.assertEqual(self.js("sndSync(P({off:['pull']}));K2.lw='pull';K2.lv={hull:2};tick();return plays()"), ["c_hull"])
        self.assertEqual(self.js("sndSync(P({off:['w_power']}));LOUD=true;WA.S.on='power';K2.lv={hull:2};tick();return plays()"), ["c_hull"])
        self.assertEqual(self.js("sndSync(P({}));K2.lw='pull';K2.lv={hull:2};tick();return plays()"), ["pull"])

    def test_sink_rate_only_when_it_is_to_be_said(self):
        run = "K2.lw='sink';for(let k=0;k<9;k++)tick();const a=plays();K2.lwSay=true;for(let k=0;k<9;k++)tick();return [a,plays()]"
        self.assertEqual(self.js("sndSync(P({off:['share']}));" + run), [[], ["sink"]])
        self.assertEqual(self.js("sndSync(P({off:['share','sink']}));" + run), [[], []])

    def test_the_speaker_shows_why(self):
        """waves: it plays, none: waits for the first tap, crossed: muted"""
        fn = re.search(r"const sndIc=.*;", sc_slate_snd.SND_JS).group(0)
        r = subprocess.run([NODE, "-e", fn + "console.log(JSON.stringify([[true,false],[true,true],[false,false]].map(q=>sndIc(...q).split('<path').length-1)))"], capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(r.stdout), [3, 1, 2])

    def test_party_and_rank_tones(self):
        self.assertEqual(self.js("MODEL.log={party:{new:{t:5,age:1}}};sndSync(P({off:['share']}));for(let k=0;k<30;k++)tick();return plays()"), ["joined"])
        self.assertEqual(self.js("MODEL.log={party:{new:{t:5,age:900}}};sndSync(P({off:['share']}));tick();return plays()"), [])
        self.assertEqual(self.js("sndSync(P({tone:{key:3,cue:'rk_read'}}));for(let k=0;k<9;k++)tick();sndSync(P({tone:{key:3,cue:'rk_read'}}));tick();return plays()"), ["rk_read"])

    def test_another_tablets_switch_and_a_failed_one(self):
        got = self.js("sndSync(P({}));const a=SND.on;sndSync(P({on:false,vol:30}));const b=[SND.on,SND.vol];ANS={ok:false};await sndSet({on:true},()=>{SND.on=true});T+=900;sndSync(P({on:false,vol:30}));return [a,b,SND.on,SND.err]")
        self.assertEqual(got, [True, [False, 30], False, "NOT SAVED. TRY AGAIN"])


class InSettings(unittest.TestCase):
    def test_the_panel(self):
        self.assertIn('id="setTab-sounds"', sc_stats.HTML_TEMPLATE)
        self.assertIn("<!--__SOUNDS__-->", sc_stats.HTML_TEMPLATE)
        self.assertNotIn("__GROUPS__", sc_csr_sounds.script() + sc_slate_snd.SND_JS)
        for g in S.page():
            for s in g[2]:
                self.assertTrue(s[1] and s[2] and s[0] in sc_sound.CUES, s)        # Play sends the id

    @unittest.skipUnless(NODE, "node not installed")
    def test_the_count(self):
        fn = re.search(r"const snCount=.*;", sc_csr_sounds.SOUNDS_JS).group(0)
        r = subprocess.run([NODE, "-e", fn + "console.log(JSON.stringify([[true,3,3],[true,5,6],[true,0,2],[false,5,5]].map(snCount)))"], capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(r.stdout), ["All On", "5 of 6 On", "Off", "Off"])


if __name__ == "__main__":
    unittest.main()
