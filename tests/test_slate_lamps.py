"""The ten lamps: amber only when there is something to act on, green only when a value proves it."""
import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_live_files  # noqa: E402
import sc_slate_lamps  # noqa: E402

NODE = shutil.which("node")
BASE = """const G=(...r)=>r.map(x=>['Gun','S3',x!=='nopower',x==='ready',true,'','']),
 M=(o)=>Object.assign({hull:100,flight:{master:'scm'},power:{sensors:true,coolers:true},weapons:G('ready','ready'),shields:{bubble:100,faces:[100,100]},ann:{}},o),
 one=(ann,o)=>lampStep({},M(Object.assign({ann},o)),0);"""


@unittest.skipUnless(NODE, "needs node")
class LampTests(unittest.TestCase):
    def run_js(self, body):
        r = subprocess.run([NODE, "-"], input=sc_slate_lamps.LAMPS_MODEL_JS + BASE + "console.log(JSON.stringify((()=>{" + body + "})()))", capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_the_games_minor_alone_is_no_warning(self):
        self.assertEqual(self.run_js("return one({wpn:'min',shld:'min',radr:'min',cool:'off'})"), {"wpn": "ok", "shld": "ok", "radr": "on", "cool": "ok"})

    def test_a_damaged_hull_keeps_every_amber(self):
        self.assertEqual(self.run_js("return one({wpn:'min',shld:'min',radr:'min'},{hull:99})"), {"wpn": "min", "shld": "min", "radr": "min"})

    def test_real_ones_stay(self):
        self.assertEqual(self.run_js("""return [one({wpn:'min'},{weapons:G('ready','nopower')}).wpn,one({wpn:'min'},{weapons:[]}).wpn,one({shld:'min'},{shields:{bubble:60,faces:[60]}}).shld,
            one({shld:'min'},{shields:{bubble:100,faces:[100,40]}}).shld,one({shld:'min'},{shields:{bubble:null}}).shld,one({radr:'min'},{power:{}}).radr,one({cool:'off'},{power:{}}).cool,one({wpn:'maj',shld:'maj'}).wpn]"""),
                         ["min", "min", "min", "min", "min", "min", "off", "maj"])

    def test_a_gun_that_stays_behind_turns_amber_after_five_seconds(self):
        self.assertEqual(self.run_js("const S={},m=M({ann:{wpn:'min'},weapons:G('ready','no')});return [0,4000,5100].map(t=>lampStep(S,m,t).wpn).concat(lampStep(S,M({ann:{wpn:'min'}}),6000).wpn,lampStep(S,m,6100).wpn)"),
                         ["ok", "ok", "min", "ok", "ok"])

    def test_red_while_the_ship_starts_waits_a_second(self):
        self.assertEqual(self.run_js("""const S={},L=(v,t)=>lampStep(S,M({ann:{wpn:v,misl:v}}),t);return [L('off',0),L('maj',100),L('maj',900),L('maj',1200),L('ok',1300),L('maj',1400)].map(x=>x.wpn+' '+x.misl)"""),
                         ["off off", "off maj", "off maj", "maj maj", "ok ok", "maj maj"])

    def test_events_stay_dark(self):
        self.assertEqual(self.run_js("return ['misl','hit','prox','pwr'].map(k=>lampLook(k,'ok')).concat(lampLook('hit','maj'),lampLook('prox','min'),lampLook('radr','on'),lampLook('shld','off'))"),
                         ["", "", "", "ok", "rd", "am", "", ""])

    def test_the_styles_reach_main(self):
        self.assertIn(".ann i.ok{", sc_live_files._main())


if __name__ == "__main__":
    unittest.main()
