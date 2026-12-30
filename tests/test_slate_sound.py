"""Warning sounds: the WAV files, playing on the PC, and which cue plays when."""
import io
import array
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import wave
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_slate  # noqa: E402
import sc_slate_snd  # noqa: E402
import sc_sound  # noqa: E402
import sc_sounds  # noqa: E402

NODE = shutil.which("node")


class SoundFileTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def secs(self, path):
        with wave.open(path) as w:
            self.assertEqual((w.getnchannels(), w.getsampwidth(), w.getframerate()), (1, 2, sc_sound.RATE))
            return w.getnframes() / w.getframerate()

    def test_every_cue_is_packed_and_shorter_than_its_repeat(self):
        lens = dict(re.findall(r"(\w+): ([\d.]+)", re.search(r"SND_LEN = \{([^}]+)\}", sc_slate_snd.SND_MODEL_JS).group(1)))
        for cue in sc_sound.CUES:
            p = sc_sound.cue_file(cue, self.dir)
            self.assertTrue(p.endswith("%s-%s.wav" % (cue, sc_sound.VERSION)), p)
            self.assertLess(self.secs(p), float(lens["hgt" if cue[1:].isdigit() else "warn" if cue.startswith("w_") else "crit" if cue.startswith("c_") else cue]))
            self.assertEqual(sc_sound.cue_file(cue, self.dir), p)

    def test_without_the_pack_plain_tones(self):
        with mock.patch.object(sc_sound, "PACK", "nope.bin"):
            p = sc_sound.cue_file("misl", self.dir)
            for cue in sc_sound.CUES:
                self.assertGreater(self.secs(sc_sound.cue_file(cue, self.dir)), .1)
        self.assertTrue(p.endswith("misl-tone.wav"))
        self.assertTrue(sc_sound.cue_file("misl", self.dir).endswith("misl-%s.wav" % sc_sound.VERSION))

    def test_three_levels_without_clipping(self):
        rms = {}
        for cue in sc_sound.CUES:
            with wave.open(sc_sound.cue_file(cue, self.dir)) as w:
                a = array.array("h", w.readframes(10 ** 7))
            self.assertLess(max(map(abs, a)), 32000, cue)
            n = sc_sound.RATE // 5
            rms[cue] = max(sum(v * v for v in a[i:i + n]) for i in range(0, len(a) - n, n))
        self.assertGreater(min(rms["pull"], rms["w_power"]), max(rms["ready"], rms["share"], rms["party"]))

    def test_the_page_loads_every_cue(self):
        page = re.search(r"SND_CUES=\[([^\]]+)\]", sc_slate_snd.SND_JS).group(1)
        self.assertEqual(sorted(re.findall(r"'(\w+)'", page)), sorted(sc_sound.CUES))

    def test_unknown_cue(self):
        for bad in ("../x", "pull.wav", "", None):
            self.assertIsNone(sc_sound.cue_bytes(bad, self.dir))
        self.assertEqual(os.listdir(self.dir), [])

    def test_play(self):
        ws = types.SimpleNamespace(PlaySound=mock.Mock(), SND_FILENAME=1, SND_ASYNC=2, SND_NODEFAULT=4)
        sc_sound._LAST[0] = -1e9
        with mock.patch.dict(sys.modules, winsound=ws):
            self.assertTrue(sc_sound.play({"cue": "misl"}, self.dir)["ok"])
            self.assertEqual(sc_sound.play({"cue": "misl"}, self.dir)["status"], "RATE_LIMITED")
            self.assertTrue(sc_sound.play({"cue": "stop"}, self.dir)["ok"])
            for bad in ({"cue": "x"}, {}, None, [1]):
                self.assertEqual(sc_sound.play(bad, self.dir)["status"], "NOT_ALLOWED")
        self.assertEqual(ws.PlaySound.call_count, 3)     # what plays is stopped first, then the cue, then stop
        self.assertEqual(ws.PlaySound.call_args[0], (None, 0))


    def test_two_kestrels_are_heard_once(self):
        ws = types.SimpleNamespace(PlaySound=mock.Mock(), SND_FILENAME=1, SND_ASYNC=2, SND_NODEFAULT=4)
        now = [100.0]
        sc_sound._LAST[0], sc_sound._LEAD[:] = -1e9, (None, -1e9)
        self.addCleanup(lambda: (sc_sound._LEAD.__setitem__(slice(None), (None, -1e9)), sc_sound._LAST.__setitem__(0, -1e9)))
        with mock.patch.dict(sys.modules, winsound=ws), mock.patch.object(sc_sound.time, "monotonic", lambda: now[0]):
            got = []
            for t, by, cue in ((0, "a", "pull"), (.4, "b", "pull"), (1.6, "a", "pull"), (2, "b", "stop"), (3, None, "gear"), (12, "b", "misl"), (12.4, "a", "misl")):
                now[0] = 100 + t
                got.append(sc_sound.play({"cue": cue, **({"by": by} if by else {})}, self.dir)["status"])
        self.assertEqual(got, ["OK", "OTHER", "OK", "OTHER", "OK", "OK", "OTHER"])

    def test_volume_on_the_pc(self):
        peak = lambda p: max(map(abs, array.array("h", wave.open(p).readframes(10 ** 7))))
        full = peak(sc_sound.volume_file("misl", self.dir, 100))
        self.assertAlmostEqual(peak(sc_sound.volume_file("misl", self.dir, 50)) / full, .25, 2)
        self.assertAlmostEqual(peak(sc_sound.volume_file("misl", self.dir, 80)) / full, .64, 2)
        ws = types.SimpleNamespace(PlaySound=mock.Mock(), SND_FILENAME=1, SND_ASYNC=2, SND_NODEFAULT=4)
        with mock.patch.dict(sys.modules, winsound=ws):
            for vol, name in ((50, "misl-pc.wav"), (100, "misl-%s.wav" % sc_sound.VERSION), ("x", "misl-%s.wav" % sc_sound.VERSION), (-4, "misl-pc.wav")):
                sc_sound._LAST[0] = -1e9
                self.assertTrue(sc_sound.play({"cue": "misl", "vol": vol}, self.dir)["ok"])
                self.assertTrue(ws.PlaySound.call_args[0][0].endswith(name), vol)


class SoundPageTests(unittest.TestCase):
    def test_in_the_page(self):
        html = sc_slate.slate_html()
        self.assertIn("function sndTick", html)
        self.assertIn("#k2sndpop", html)

    @unittest.skipUnless(NODE, "node not installed")
    def test_which_cue_when(self):
        js = "const module={exports:{}};" + sc_slate_snd.SND_MODEL_JS + """
const run=(q)=>{const S={},o=[];q.forEach((x,k)=>{const c=sndStep(S,Object.assign({mode:'all',pull:false,sink:false,misl:false,ready:false,crit:[]},x),k/10);if(c)o.push([k,c])});return o};
const rep=(x,n)=>Array.from({length:n},()=>x);
console.log(JSON.stringify([
 run([...rep({sink:true},20),...rep({pull:true},20),...rep({},5)]),
 run(rep({sink:true},40)),
 run([...rep({crit:['hull']},30),...rep({},2),...rep({crit:['hull']},3)]),
 run([...rep({pull:true,crit:['o2']},3),...rep({crit:['o2']},3)]),
 run([...rep({misl:true},35),...rep({misl:true,pull:true},2)]),
 run([...rep({ready:true},30),...rep({},20),...rep({ready:true},14)]),
 run([...rep({ready:true,sink:true},3),...rep({ready:true},20)]),
 run(rep({mode:'ground',misl:true,ready:true,crit:['o2']},9)), run(rep({mode:'ground',pull:true},2)), run(rep({mode:'off',pull:true},9)),
 run(rep({misl:true,crit:['hull','o2']},80)), run([...rep({misl:true},40),...rep({},30),...rep({misl:true},3),...rep({},120),...rep({misl:true},3)]),
 run([...rep({gear:true},30),...rep({},20),...rep({gear:true},5),...rep({},110),...rep({gear:true,mode:'ground'},3)]),
 run(rep({warn:'w_hull',crit:['hull']},5).concat(rep({crit:['hull']},30))), run(rep({arr:7,ready:true},26)), run(rep({arr:7,mode:'ground'},5)),
 run(rep({misl:true,shields:3,crit:['hull']},90)), run(rep({shields:3,mode:'ground'},5))]))"""
        r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), [
            [[0, "sink"], [20, "pull"], [36, "pull"], [40, "stop"]],
            [[0, "sink"], [35, "sink"]],
            [[0, "c_hull"], [32, "c_hull"]],
            [[0, "pull"], [3, "stop"], [4, "c_o2"]],
            [[0, "misl"], [33, "misl2"], [35, "pull"]],
            [[0, "ready"], [50, "ready"]],
            [[0, "sink"], [15, "ready"]],
            [], [[0, "pull"]], [],
            [[0, "misl"], [33, "c_hull"], [54, "c_o2"], [76, "misl2"]],
            [[0, "misl"], [33, "misl2"], [70, "misl2"], [193, "misl"]],
            [[0, "gear"], [165, "gear"]],
            [[0, "w_hull"], [5, "stop"]], [[0, "arrive"], [24, "ready"]], [],
            [[0, "misl"], [33, "c_hull"], [54, "shields"], [79, "misl2"]], []])

    @unittest.skipUnless(NODE, "node not installed")
    def test_shields_down_once_and_only_in_a_fight(self):
        js = "const module={exports:{}};" + sc_slate_snd.SND_MODEL_JS + """
const run=q=>{const A={};return q.map(([v,f],k)=>sndShields(A,v,f,k*6))};
console.log(JSON.stringify([run([[100,1],[40,1],[0,1],[0,1],[10,1],[0,1],[25,1],[0,1]]),run([[100,0],[0,0]]),run([[0,1],[0,1]]),run([[100,1],[null,1],[0,1]])]))"""
        r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        n = None
        self.assertEqual(json.loads(r.stdout), [[n, n, 12, n, n, n, n, 42], [n, n], [n, n], [n, n, n]])

    @unittest.skipUnless(NODE, "node not installed")
    def test_arrival_but_not_a_drop_out(self):
        js = "const module={exports:{}};" + sc_slate_snd.SND_MODEL_JS + """
const fly=(ds,after)=>{const A={};ds.forEach((d,k)=>sndArr(A,{state:'traveling',dist:d},k));return [0,3,6].map(x=>sndArr(A,after,ds.length+x))};
console.log(JSON.stringify([fly([1000,500,5],{state:'off'}),fly([1000,500,5],null),fly([1000,500],{state:'off'}),fly([null],null),[sndArr({},{state:'aligning'},1)]]))"""
        r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), [[3, 3, None], [3, 3, None], [None] * 3, [None] * 3, [None]])



@unittest.skipUnless(NODE, "node not installed")
class HeightTests(unittest.TestCase):
    """the height on landing: each mark once, while sinking with the gear out"""

    def said(self, hs, **k):
        """hs: height every 0.1 s. Returns the cues in order"""
        i = {"on": True, "vsi": -3, "gear": True, "landed": False, "fight": False, **k}
        js = ("const module={exports:{}};" + sc_slate_snd.SND_MODEL_JS + "const H={},S={},o=[];%s.forEach((h,k)=>{const i=Object.assign(%s,{h}),t=k/10,"
              "g=sndHeight(H,i,t),c=sndStep(S,{mode:%s,crit:[],sink:i.sink,hgt:g},t);if(c)o.push(c)});process.stdout.write(JSON.stringify(o))"
              % (json.dumps(hs), json.dumps(i), json.dumps(k.get("mode", "all"))))
        r = subprocess.run([NODE, "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    DOWN = [120 - k * .5 for k in range(238)]       # 5 m/s

    def test_a_landing(self):
        for mode in ("all", "ground", "off"):       # a switch of its own
            self.assertEqual(self.said(self.DOWN, mode=mode), ["h100", "h50", "h30", "h20", "h10"])

    def test_quiet(self):
        for k in ({"on": False}, {"gear": False}, {"landed": True}, {"fight": True}, {"vsi": 0}, {"vsi": 2}, {"vsi": None}):
            self.assertEqual(self.said(self.DOWN, **k), [], k)
        self.assertEqual(self.said([None] * 20), [])

    def test_hovering_at_a_mark_says_it_once(self):
        self.assertEqual(self.said([52, 51, 50, 51, 49, 51, 49.5, 50.5, 49] * 5), ["h50"])

    def test_again_after_climbing(self):
        self.assertEqual(self.said([55, 49] + [48] * 15 + [90] + [60] * 5 + [49]), ["h50", "h50"])

    def test_a_missed_mark_is_not_said_late(self):
        self.assertEqual(self.said([80, 12, 11.5]), [])             # over an edge: 50, 30 and 20 are all wrong at 12 m
        self.assertEqual(self.said([80, 29, 28]), ["h30"])

    def test_sink_rate_goes_first(self):
        self.assertEqual(self.said([60, 55, 50, 49, 48], sink=True), ["sink"])

    def test_off_by_default(self):
        self.assertIn("h50", sc_sounds.public(sc_sounds.clean({}))["off"])


if __name__ == "__main__":
    unittest.main()
