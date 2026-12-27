"""Contract share alert: from the log's lines to what Kestrel shows."""
import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_livelog  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_share  # noqa: E402
import sc_slate_snd  # noqa: E402

NODE = shutil.which("node")
ZERO = "00000000-0000-0000-0000-000000000000"
MID = "75f26ce3-3a73-4129-8349-a65cad71abad"
TITLE = "Clear the Board <EM4>[175 Rep] [BP]</EM4>"


def at(s, body):
    return "<2026-12-23T18:00:%06.3fZ> [Notice] %s [Team_CoreGameplayFeatures][Missions][Comms]" % (s, body)


def shared(s, n=144, title=TITLE, mid=MID):
    return [at(s, "<MissionShared> Received share push message: ownerId[2041] - missionId[%s]" % mid),
            at(s + .2, '<SHUDEvent_OnNotification> Added notification "Contract Shared: %s: " [%d] to queue. New queue size: 1, '
                       'MissionId: [%s], ObjectiveId: []' % (title, n, ZERO))]


def step(s, act, n=144, title=TITLE):
    return at(s, '<UpdateNotificationItem> Notification "Contract Shared: %s: " [%d], Action: %s' % (title, n, act))


def accepted(s, mid=MID, title=TITLE):
    return at(s, '<SHUDEvent_OnNotification> Added notification "Contract Accepted:  %s: " [145] to queue. New queue size: 1, '
                 'MissionId: [%s], ObjectiveId: []' % (title, mid))


class LogTests(unittest.TestCase):
    def ask(self, *lines):
        s = sc_livelog.LogState()
        for ln in lines:
            s.feed(ln)
        self.t0 = sc_livelog.line_time(lines[0])
        return s.state()["asks"][-1]

    def test_accepted_by_its_banner(self):          # LIVE 2026-12-23
        a = self.ask(*shared(31.4), step(31.718, "Next"), step(33.279, "StartFade"), step(33.279, "Remove"), accepted(34.957))
        self.assertEqual((a["open"], a["took"], a["rep"], a["bp"], a["mid"]), (False, True, 175, True, MID))
        self.assertAlmostEqual(a["up"] - self.t0, .718, 3)

    def test_left_alone_is_missed(self):            # LIVE 2026-12-21: 5 s, a second to fade
        a = self.ask(*shared(13.7), step(13.978, "Next"), step(18.937, "StartFade"), step(19.929, "Remove"))
        self.assertEqual((a["open"], a.get("took")), (True, None))
        self.assertAlmostEqual(a["gone"] - a["up"], 5.951, 3)

    def test_declined_is_answered(self):
        a = self.ask(*shared(31.4), step(31.718, "Next"), step(33.279, "StartFade"), step(33.279, "Remove"))
        self.assertEqual((a["open"], a.get("took")), (False, None))

    def test_blank_titles_match_by_mission(self):
        a = self.ask(*shared(1, title="~mission(Contractor|DestroyProbeTitle)"), accepted(4, title="Destroy the Red Wind Probe"))
        self.assertTrue(a["took"])

    def party(self, *acts):                        # LIVE 2026-12-25: the text runs over two lines
        two = lambda s, head, tail: [at(s, head + "Pilot_A").split(" [Team_")[0], "<2026-12-23T18:00:%06.3fZ> Party Invite Received: Accept Invitation?: %s" % (s, tail)]
        out = two(7.179, '<SHUDEvent_OnNotification> Added notification "', '" [17] to queue. New queue size: 1, MissionId: [%s], ObjectiveId: []' % ZERO)
        for s, act in acts:
            out += two(s, '<UpdateNotificationItem> Notification "', '" [17], Action: %s [Team_CoreGameplayFeatures][Missions][Comms]' % act)
        return self.ask(*out)

    def test_party_invite(self):
        a = self.party((7.182, "Next"))
        self.assertEqual((a["kind"], a["who"], a["open"], a["gone"]), ("party", "Pilot_A", True, None))
        self.assertAlmostEqual(a["up"] - self.t0, .182, 3)
        self.assertFalse(self.party((7.182, "Next"), (9.118, "StartFade"), (9.118, "Remove"))["open"])      # accepted
        a = self.party((7.182, "Next"), (27.2, "StartFade"), (28.2, "Remove"))
        self.assertTrue(a["open"] and a["gone"])

    def test_ages(self):
        s = sc_livelog.LogState()
        for ln in shared(31.4) + [step(32, "Next")]:
            s.feed(ln)
        log = sc_livelog.share_ages(s.state(), sc_livelog.line_time(at(0, "")) + 34.5)
        self.assertEqual(log["asks"][0]["age"], {"added": 3.5, "up": 2.5, "gone": None})
        self.assertIsNone(sc_livelog.share_ages(None))


@unittest.skipUnless(NODE, "node not installed")
class ViewTests(unittest.TestCase):
    def js(self, body):
        src = ("const module={exports:{}};" + sc_slate_snd.SND_MODEL_JS + sc_slate_share.SHARE_MODEL_JS
               + "const A=(what,age,x)=>Object.assign({kind:'contract',what,t:100-(age.added||0),nid:'1',open:true,rep:400,bp:true,"
                 "age:Object.assign({added:0,up:null,gone:null},age)},x);console.log(JSON.stringify((()=>{" + body + "})()))")
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_names(self):
        got = self.js("return ['Ferret Out ~mission(TargetName)','Preemptive Strike On ~mission(TargetName)','Defend ~mission(Location) From Mercs',"
                      "'~mission(Contractor|DestroyProbeTitle)','Clear the Board'].map(shareName)")
        self.assertEqual(got, ["Ferret Out", "Preemptive Strike", "Defend … From Mercs", "Unnamed Contract", "Clear the Board"])

    def test_countdown_then_missed_then_gone(self):
        got = self.js("return [{added:1},{added:2,up:1.5},{added:6,up:5.4},{added:8,up:7,gone:1},{added:130,up:129,gone:123}]"
                      ".map(a=>{const v=shareView([A('X',a)]);return v&&[v.mode,v.left??v.ago]})")
        self.assertEqual(got, [["new", 5], ["new", 3.5], ["new", 0], ["missed", 1], None])

    def test_several(self):
        got = self.js("const v=shareView([A('Old',{added:9,up:8,gone:2}),A('B',{added:3,up:2}),A('C',{added:1})]);return [v.mode,v.n,v.name]")
        self.assertEqual(got, ["new", 2, "C"])

    def test_party_cards(self):
        got = self.js("const P=(kind,age,x)=>Object.assign(A(null,age),{kind,who:'Pilot_A'},x),f=v=>v&&[v.kind,v.mode,v.name,v.n,v.left??v.ago];return ["
                      "f(shareView([P('party',{added:3,up:2})])),f(shareView([P('launch',{added:19,up:18})])),f(shareView([P('party',{added:30,up:29,gone:8})])),"
                      "f(shareView([A('X',{added:3,up:2}),P('party',{added:1})])),"                                  # counted by kind
                      "f(shareView([P('party',{added:30,up:29,gone:8}),P('party',{added:4,up:3,gone:1},{open:false})]))]")    # invited again, accepted
        self.assertEqual(got, [["party", "new", "Pilot_A", 1, 18], ["launch", "new", "Pilot_A", 1, 2], ["party", "missed", "Pilot_A", 1, 8],
                               ["party", "new", "Pilot_A", 1, 20], None])

    def test_pens_by_what_they_are(self):
        src = sc_slate.SLATE_JS
        i = src.index("function pens(lo){")
        fn = src[i:src.index("\nfunction LIVESET", i)]
        got = self.js(fn + ";const h='crlf_consumable_healing_01';return [pens({medPen_attach_1:h,medPen_attach_2:h,oxyPen_attach_1:h,oxyPen_attach_2:h}),"
                      "pens({medPen_attach_1:h,oxyPen_attach_1:'crlf_consumable_oxygen_01',oxyPen_attach_2:'crlf_consumable_overdoseRevival_01',medPen_attach_2:'Default'}),pens({})]")
        self.assertEqual(got, [{"med": 4, "oxy": 0, "pen": 0}, {"med": 1, "oxy": 1, "pen": 1}, {"med": None, "oxy": None, "pen": None}])

    def test_not_shown(self):
        got = self.js("const a=A('X',{added:8,up:7,gone:1});return [shareView([A('X',{added:3,up:2},{open:false})]),shareView([A('X',{added:3,up:2},{took:true})]),"
                      "shareView([a],new Set([shareKey(a)])),shareView([a,A('X',{added:2},{open:false,took:true})]),"     # shared again and taken
                      "shareView([{kind:'party',who:'P',t:1,open:true}]),shareView(null)]")
        self.assertEqual(got, [None] * 6)

    def test_chime_once_each_and_after_the_warnings(self):
        got = self.js("const S={},o=[],q=[{share:'a'},{share:'a'},{share:'a',pull:true}];for(let k=0;k<70;k++){const i=k<15?{share:'a'}:k<17?{share:'b',pull:true}:k<40?{share:'b'}:{share:'b',ready:true};"
                      "const c=sndStep(S,Object.assign({mode:'all',crit:[]},i),k/10);if(c)o.push([k,c])}return [o,sndStep({},{mode:'ground',crit:[],share:'a'},1)]")
        self.assertEqual(got, [[[0, "share"], [15, "pull"], [17, "stop"], [18, "share"], [63, "ready"]], None])

    def test_party_prompts_sound_different_and_end_when_answered(self):
        got = self.js("return ['party','launch','share'].map(kind=>{const S={},o=[];for(let k=0;k<60;k++){const c=sndStep(S,{mode:'all',crit:[],"
                      "share:k<8?'a':null,kind},k/10);if(c)o.push([k,c])}return o})")
        self.assertEqual(got, [[[0, k], [8, "stop"]] for k in ("party", "launch", "share")])


class PageTests(unittest.TestCase):
    def test_in_the_page(self):
        html = sc_slate.slate_html()
        for s in ("function shareTick", "#k2share{", "function shareView"):
            self.assertIn(s, html)


if __name__ == "__main__":
    unittest.main()
