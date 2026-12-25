"""Keeping the tablet's screen on: the video Safari needs, and the SCREEN key around it."""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate  # noqa: E402
import sc_slate_wake  # noqa: E402

NODE = shutil.which("node")

STUB = r"""
const on={},vids=[],toasts=[],out={},store={};let allow=!SAFARI,fs=null,fsCalls=0;
const fake=t=>({tag:t,offsetHeight:0,remove(){vids.pop()},style:{},attrs:{},ev:{},paused:true,currentTime:0,plays:0,
  setAttribute(k,v){this.attrs[k]=v},addEventListener(n,f){this.ev[n]=f},
  play(){this.plays++;if(!allow)return Promise.reject(new Error('NotAllowedError'));this.paused=false;return Promise.resolve()},
  pause(){if(!this.paused){this.paused=true;this.ev.pause&&this.ev.pause()}}});
const document={hidden:false,documentElement:{requestFullscreen(){fsCalls++;fs=this;return Promise.resolve()}},
  get fullscreenElement(){return fs},exitFullscreen(){fs=null;return Promise.resolve()},body:{appendChild(v){vids.push(v)}},createElement:fake,
  addEventListener(n,f){(on[n]=on[n]||[]).push(f)}};
const nav=SAFARI?{standalone:false,audioSession:{type:'auto'}}:{};
Object.defineProperty(globalThis,'navigator',{value:nav,configurable:true});
const window={isSecureContext:false},matchMedia=()=>({matches:false}),localStorage={getItem:k=>store[k]??null,setItem:(k,v)=>{store[k]=v}};
globalThis.innerWidth=1408;globalThis.innerHeight=838;
const phone=false,app={},getComputedStyle=()=>({background:'x'}),screen={width:1210,height:834},addEventListener=()=>{};document.body.style={setProperty(){}};document.documentElement.style={setProperty(){},removeProperty(){}};
const $=()=>null,ic=()=>'',toast=(...a)=>toasts.push(a[2]);
const setTimeout=f=>globalThis.setImmediate(f);
const rest=async()=>{for(let i=0;i<5;i++)await new Promise(r=>setImmediate(r))};
const target=btn=>({closest:s=>btn&&s==='#scrBtn'?{}:null});
const tap=(btn)=>{for(const n of ['touchend','click'])for(const f of on[n])f({target:target(btn),stopPropagation(){}})};
const show=h=>{document.hidden=h;document.visibilityState=h?'hidden':'visible';for(const f of on.visibilitychange)f()};
"""


def screen_js():
    s = sc_slate.SLATE_JS
    return s[s.index("const KA_MP4="):s.index("function threatBell()")]


@unittest.skipUnless(NODE, "node not installed")
class ScreenKeyTests(unittest.TestCase):
    def run_js(self, body, safari=True):
        js = (f"const SAFARI={json.dumps(safari)};" + STUB + sc_slate_wake.WAKE_JS + screen_js()
              + "(async()=>{await rest();" + body + ";console.log(JSON.stringify(out))})();")
        r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_home_screen_app_fills_the_screen(self):
        r = self.run_js("out.g=[webGap(1408,938,1210,834),webGap(1408,938,834,1210),webGap(970,1376,834,1210),webGap(1408,970,1210,834),"
                        "webGap(700,938,1210,834),webGap(1408,838,1210,834)]")
        r2 = self.run_js("innerHeight=838;out.a=fsCan();innerHeight=938;out.b=fsCan();innerHeight=970;out.c=fsCan()")
        self.assertEqual(r2, {"a": True, "b": False, "c": True})     # 938: the app, though it says it isn't
        self.assertEqual(r["g"], [32, 32, 31, 0, 0, 0])      # iPad M4 11 inch: across, upright, full already, Split View, Safari

    def test_margins_by_mode(self):
        r = self.run_js("""const st={};document.documentElement.style={setProperty(k,v){st[k]=v},removeProperty(k){delete st[k]}};
          const see=(h,f)=>{innerHeight=h;fs=f;edgeFill();return [st['--sat']||'',st['--sab']||'',st['--gap']]};
          out.safari=see(838,null);out.full=see(970,{});out.app=see(938,null);out.back=see(838,null);
          const mk=document.createElement;document.createElement=t=>Object.assign(mk(t),{offsetHeight:938});out.odd=see(970,null)""")
        self.assertEqual(r, {"safari": ["", "0px", "0px"], "full": ["0px", "0px", "0px"], "app": ["", "0px", "32px"], "back": ["", "0px", "0px"],
                             "odd": ["", "0px", "32px"]})      # the page says 970, a fixed element gets 938

    def test_home_screen_app_never_goes_fullscreen(self):
        r = self.run_js("out.can=fsCan()")
        self.assertTrue(r["can"])
        js = STUB.replace("matches:false", "matches:true")
        self.assertIn("matches:true", js)
        code = ("const SAFARI=true;" + js + sc_slate_wake.WAKE_JS + screen_js()
                + "(async()=>{await rest();allow=true;tap(true);await rest();console.log(JSON.stringify([fsCan(),fsCalls,SCR.how]))})();")
        p = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), [False, 0, "video"])

    def test_safari_waits_for_a_tap_then_plays_unmuted_and_unlooped(self):
        r = self.run_js("""out.before=SCR.how;out.led=scrHtml().includes(' wait"');out.toasts=toasts.slice();
          allow=true;tap();await rest();const v=vids[0];
          Object.assign(out,{after:SCR.how,ledAfter:scrHtml().includes(' wait"'),paused:v.paused,muted:!!v.muted||'muted' in v.attrs,
            loop:!!v.loop||'loop' in v.attrs,inline:'playsinline' in v.attrs,mix:navigator.audioSession.type,n:vids.length})""")
        self.assertEqual(r, {"before": "blocked", "led": True, "toasts": ["Tap once to keep the screen on"],
                             "after": "video", "ledAfter": False, "paused": False, "muted": False, "loop": False,
                             "inline": True, "mix": "ambient", "n": 1})

    def test_jumps_back_before_the_end(self):
        r = self.run_js("""const v=vids[0];v.currentTime=7.9;v.ev.timeupdate();out.a=v.currentTime;
          v.currentTime=8.2;v.ev.timeupdate();out.b=v.currentTime""")
        self.assertEqual(r, {"a": 7.9, "b": 0.1})

    def test_a_refused_tap_can_be_tried_again(self):
        r = self.run_js("""tap();await rest();out.first=SCR.how;allow=true;tap();await rest();out.second=SCR.how;out.toasts=toasts.length""")
        self.assertEqual(r, {"first": "blocked", "second": "video", "toasts": 1})

    def test_first_tap_on_the_screen_key_starts_it(self):
        r = self.run_js("""fs=document.documentElement;allow=true;tap(true);await rest();out.on=SCR.on;out.how=SCR.how""")
        self.assertEqual(r, {"on": True, "how": "video"})

    def test_screen_key_off_stays_off(self):
        r = self.run_js("""allow=true;tap();await rest();fs=document.documentElement;tap(true);await rest();tap();await rest();
          out.on=SCR.on;out.paused=vids[0].paused;out.pref=store['csr.awake']""")
        self.assertEqual(r, {"on": False, "paused": True, "pref": "0"})

    def test_picks_up_after_a_pause_and_after_the_tab_was_hidden(self):
        r = self.run_js("""allow=true;tap();await rest();const v=vids[0];v.pause();await rest();out.pause=v.paused;
          show(true);await rest();out.hidden=v.paused;show(false);await rest();out.back=v.paused""")
        self.assertEqual(r, {"pause": False, "hidden": True, "back": False})

    def test_android_keeps_the_muted_loop_without_a_tap(self):
        r = self.run_js("""const v=vids[0];Object.assign(out,{how:SCR.how,muted:v.muted,loop:v.loop,toasts:toasts.length})""", False)
        self.assertEqual(r, {"how": "video", "muted": True, "loop": True, "toasts": 0})


class WakeVideoTests(unittest.TestCase):
    def test_video_has_picture_and_sound_and_is_long_enough(self):
        b = base64.b64decode(sc_slate_wake.WAKE_MP4, validate=True)
        self.assertEqual(b[4:8], b"ftyp")
        self.assertIn(b"avc1", b)
        self.assertIn(b"mp4a", b)
        i = b.index(b"mvhd")
        scale, length = int.from_bytes(b[i + 16:i + 20], "big"), int.from_bytes(b[i + 20:i + 24], "big")
        self.assertGreater(length / scale, 9)
        self.assertLess(len(b), 6000)

    def test_in_the_page_before_the_code_that_uses_it(self):
        h = sc_slate.slate_html()
        self.assertEqual(len(re.findall(r"const KA_SND=", h)), 1)
        self.assertLess(h.index("const KA_SND="), h.index("function scrVideo("))
        self.assertLess(h.index("const WAKE_TAP="), h.index("const SCR="))


if __name__ == "__main__":
    unittest.main()
