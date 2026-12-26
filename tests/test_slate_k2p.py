"""WEAPONS and POWER pages, GIMBALS and FLIGHT READY keys, performance charts (sc_slate_k2p)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_slate  # noqa: E402
import sc_slate_k2p  # noqa: E402
import sc_slate_warn  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")


def page_actions():
    """Every game action a key on the page can send."""
    js = sc_slate.SLATE_JS
    acts = set(re.findall(r"act:'([A-Za-z_]+)'", js)) | set(re.findall(r"'(v_[a-z_]+)'", js))
    acts |= {"emote_" + e for e in re.search(r"const EMOTES=\[([^\]]+)\]", js).group(1).replace("'", "").split(",")}
    return acts | set(re.findall(r"'(v_[a-z_]+)'", sc_slate_k2p.K2P_JS + sc_slate_warn.WARN_JS))


class PageActionTests(unittest.TestCase):
    def test_every_page_key_is_allowed(self):
        acts = set(re.findall(r"'(v_[a-z_]+)'", sc_slate_k2p.K2P_JS))
        self.assertEqual(len(acts), 32)
        self.assertEqual(acts - sc_stats.SLATE_ACTIONS, set())

    def test_nothing_else_got_in(self):
        """the allowlist is exactly what the page's keys send"""
        self.assertEqual(sc_stats.SLATE_ACTIONS - page_actions(), set())

    def test_on_and_off_not_toggles(self):
        acts = set(re.findall(r"'(v_[a-z_]+)'", sc_slate_k2p.K2P_JS))
        self.assertEqual({a for a in acts if "toggle" in a}, {"v_ifcs_proximity_assist_toggle", "v_ifcs_vector_decoupling_toggle",
                          "v_toggle_qdrive_engagement"})  # JUMP: the game has only the toggle, sent only when ready

    def test_assists_read_the_setting(self):
        """proximity assist is enabled without being active, the page showed it as off"""
        self.assertIn("I[f].enabled", sc_slate_k2p.K2P_JS)
        self.assertNotIn("I[f].active", sc_slate_k2p.K2P_JS)

    def test_server_refuses_what_the_pages_dont_send(self):
        for bad in ("v_power_toggle_shields", "v_weapon_gimbals_state_toggle", "v_ifcs_speed_limiter_up",
                    "v_ifcs_core_off", "v_salvage_toggle_gimbal_mode"):
            self.assertEqual(sc_stats.slate_action({"action": bad})["status"], "NOT_ALLOWED")

    def test_pages_in_the_page(self):
        html = sc_slate.slate_html()
        self.assertIn("function pgDraw", html)
        self.assertIn("#k2pg{", html)
        self.assertIn("pwrBlk:", html)


@unittest.skipUnless(NODE, "node not installed")
class PageLogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        with open(os.path.join(cls._td.name, "p.js"), "w", encoding="utf-8") as fh:
            fh.write(sc_slate_k2p.K2P_MODEL_JS)

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def js(self, body):
        src = "const K=require('./p.js');process.stdout.write(JSON.stringify((()=>{" + body + "})()))"
        r = subprocess.run([NODE, "-e", src], cwd=self._td.name, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_region_names(self):
        # Asia and Australia share the first two letters. All but usw2 are from real logs
        import sc_stats
        ids = ["pub_ape1a_13459838_010", "pub_apse2a_13459838_010", "pub_euw1b_1_050", "pub_use1b_1_001", "pub_usw2a_1_001", "pub_sae1a_1_001"]
        self.assertEqual(self.js("return %s.map(K.netRegion)" % json.dumps(ids)), ["ASIA", "AUSTRALIA", "EUROPE", "US EAST", "US WEST", "SAE1"])
        self.assertIsNone(self.js("return K.netRegion(null)"))
        for code, name in sc_stats.REGION_NAMES.items():
            self.assertEqual(self.js("return K.netRegion('pub_%sa_1_1')" % code), name.upper())

    def test_gunner_shields_are_off_in_nav(self):
        # Asgard turret in quantum (2026-12-26): the stream sends 0 on every face
        html = sc_slate.slate_html()
        self.assertIn("nav?'OFF':tot==null?", html)
        self.assertIn("s0==='wait'&&k2M()==='NAV'?'nav':s0", html)

    def test_ping_starts_the_second_row(self):
        got = self.js("const L=s=>s.split(' ').map(id=>({id})),f=(s,lead,up)=>{const l=K.pingFirst(L(s),lead,up).map(b=>b.id),n=lead+l.length,c=n<12?Math.ceil(n/2):up?4:6;return [l.indexOf('ping')+lead-c,l.length]};"
                      "return [f('fr gear ping doors locks lights atc pgp destr',3),f('qt gear vtol ping doors locks lights atc destr',3),f('qt gear wings vtol ping doors locks lights destr',3,true),"
                      "f('ping doors locks lights power pgp destr',0),f('ping lights',1),f('doors lights',0)]")
        self.assertEqual(got[:4], [[0, 9], [0, 9], [0, 9], [0, 7]])     # Asgard, a ship with VTOL, upright, a rover
        self.assertEqual(got[4][1], 2)
        self.assertEqual(got[5][1], 2)

    def test_cold_is_main_power_or_engines_off(self):
        got = self.js("const all={powerplants:true,engines:true};return [K.pgCold(true,all),K.pgCold(true,{powerplants:true}),"
                      "K.pgCold(true,{engines:true}),K.pgCold(true,{}),K.pgCold(false,{}),"
                      "K.pgCold(true,{powerplants:true,engines:true,weapons:true})]")
        # shields off alone (NAV) is not cold, no power block is not cold
        self.assertEqual(got, [False, True, True, True, False, False])

    def test_key_change_waits(self):
        got = self.js("const st={s:false,at:null},o=[];"
                      "o.push(K.pgHold(st,true,0,false));o.push(K.pgHold(st,true,1000,false));"
                      "o.push(K.pgHold(st,true,1600,true));o.push(K.pgHold(st,true,1700,false));"
                      "o.push(K.pgHold(st,false,1800,false));o.push(K.pgHold(st,true,1900,false));"
                      "o.push(K.pgHold(st,false,2000,false));o.push(K.pgHold(st,false,3600,false));return o")
        # 1.5 s before it flips, a finger on the deck holds it, a flicker back resets the wait
        self.assertEqual(got, [False, False, False, True, True, True, True, False])

    def test_tap_on_the_lit_state_sends_nothing(self):
        self.assertEqual(self.js("return [K.pgSend(true,true),K.pgSend(false,true),K.pgSend(null,true)]"),
                         [False, True, False])

    def test_chart_breaks_at_gaps(self):
        got = self.js("return [K.pgPath([10,20,null,30],5,40,10,0,40),K.pgPath([],5,40,10,0,40),K.pgPath([99],2,10,10,0,40)]")
        self.assertEqual(got, ["M10.0 7.5L20.0 5.0M40.0 2.5", "", "M10.0 0.0"])


if __name__ == "__main__":
    unittest.main()
