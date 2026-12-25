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

NODE = shutil.which("node")


class SoundFileTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        sc_sound._NO_VOICE.clear()
        self.addCleanup(sc_sound._NO_VOICE.clear)

    def secs(self, path):
        with wave.open(path) as w:
            self.assertEqual((w.getnchannels(), w.getsampwidth(), w.getframerate()), (1, 2, sc_sound.RATE))
            return w.getnframes() / w.getframerate()

    def test_every_cue_is_packed_and_shorter_than_its_repeat(self):
        lens = dict(re.findall(r"(\w+): ([\d.]+)", re.search(r"SND_LEN = \{([^}]+)\}", sc_slate_snd.SND_MODEL_JS).group(1)))
        say = lambda text, path: sc_sound.tone(300, 300, 0.7)
        for cue in sc_sound.CUES:
            p = sc_sound.cue_file(cue, self.dir, say)
            self.assertTrue(p.endswith("%s-%s.wav" % (cue, sc_sound.VERSION)), p)
            self.assertLess(self.secs(p), float(lens["warn" if cue.startswith("w_") else cue]))
            self.assertEqual(sc_sound.cue_file(cue, self.dir, say), p)

    def test_without_the_pack_plain_tones(self):
        with mock.patch.object(sc_sound, "PACK", "nope.bin"):
            p = sc_sound.cue_file("misl", self.dir)
        self.assertTrue(p.endswith("misl-tone.wav"))
        self.assertTrue(sc_sound.cue_file("misl", self.dir).endswith("misl-%s.wav" % sc_sound.VERSION))

    def test_pull_up_is_the_whoop_and_the_pcs_own_voice(self):
        say = mock.Mock(return_value=sc_sound.tone(300, 300, 0.5))
        a = sc_sound.cue_file("pull", self.dir, say)
        self.assertAlmostEqual(self.secs(a), 0.74 + 0.5 + 0.05, 2)
        self.assertEqual(sc_sound.cue_file("pull", self.dir, say), a)
        say.assert_called_once()
        self.assertEqual(say.call_args[0][0], "Pull up!")
        self.assertTrue(sc_sound.cue_file("sink", self.dir, lambda *x: None).endswith("sink-tone.wav"))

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
 run(rep({mode:'ground',misl:true,ready:true,crit:['o2']},9)), run(rep({mode:'ground',pull:true},2)), run(rep({mode:'off',pull:true},9))]))"""
        r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), [
            [[0, "sink"], [20, "pull"], [35, "pull"], [40, "stop"]],
            [[0, "sink"], [35, "sink"]],
            [[0, "alarm"], [32, "alarm"]],
            [[0, "pull"], [3, "stop"], [4, "alarm"]],
            [[0, "misl"], [33, "misl"], [35, "pull"]],
            [[0, "ready"], [24, "ready"], [30, "stop"], [50, "ready"]],
            [[0, "sink"], [12, "ready"]],
            [], [[0, "pull"]], []])


if __name__ == "__main__":
    unittest.main()
