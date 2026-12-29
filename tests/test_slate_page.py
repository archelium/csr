"""The Kestrel slate page: light, no mock data, no action hooks, the parts the live model fills."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate  # noqa: E402

MOCK_STRINGS = ("LtFreeman", "Xenthos", "Disturbed164", "PaleHorse", "Kaito_SC", "82,312,450", "archelium",
                "Shallow Fields", 'id="demo"', "Ihsanbasher", "SpaceDude7", "Kramada")


class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = sc_slate.slate_html()

    def test_no_mock_data(self):
        for s in MOCK_STRINGS:
            self.assertNotIn(s, self.html, s)

    def test_size(self):
        self.assertLess(len(self.html), 700_000)
        for m in re.finditer(r"data:image[^\"')]+", self.html):
            self.assertLess(len(m.group(0)), 8192)

    def test_parts_present(self):
        for i in ('id="threat"', 'id="bezel"', 'id="page-ship"', 'id="m3"', 'id="mapSys"', 'id="mapSurf"', 'id="waitPanel"',
                  'scrBtn', 'bellBtn', "KESTREL"):
            self.assertIn(i, self.html, i)

    def test_foot_sys_you_parts_present(self):
        for i in ('id="page-sys"', 'id="page-you"', 'id="dollFig"', 'class="vgrid"'):
            self.assertIn(i, self.html, i)

    def test_no_foot_sys_you_demo_values(self):
        for s in ("40 m from you", "as of 12:16", "96 bpm", "2 h 14 min", "+79,500", "82.3 M", "57.5 km",
                  "Testudo set", "2 medpens", "hull 92%", "48 decoys", "Testudo · medium"):
            self.assertNotIn(s, self.html, s)

    def test_log_pages_and_empty_states(self):
        for i in ('id="page-msn"', 'id="page-feed"', 'id="page-nav"', 'id="page-ppl"',
                  "NO ACTIVE CONTRACTS", "NO NOTICES", "NO SHIP LOSSES LOGGED"):
            self.assertIn(i, self.html, i)

    def test_display_wording(self):
        """status texts read like a cockpit display, not like chat"""
        for s in ("look fine", "looks fine", "Nothing waiting", "you left it", "Safe without a helmet", "tap to stop"):
            self.assertNotIn(s, self.html, s)

    def test_no_demo_stops_or_party(self):
        for s in ('Port Tressler<span class="r">', "ARC-L4 · 42 Gm", "42 min ago", "PARTY · 3", "1 near you</span>"):
            self.assertNotIn(s, self.html, s)

    def test_party_and_answers_from_the_log(self):
        for s in ('id="pplParty"', 'id="navParty"', 'id="pplNames"', 'id="navQt"', "ANSWER IN GAME", "G.asks", "G.party",
                  "NO PARTY"):
            self.assertIn(s, self.html, s)

    def test_no_mock_starting_values(self):
        for v in ('id="spd">370<', 'id="bst">8%<', 'id="o2v">63%<', 'id="o2t">14 min<', "In space · no air",
                  "DECOYS <b>48</b>", "QT <b>100%</b>", "Marauder · top turret", "NIGHT VIS <b", 'id="mode">SCM<',
                  "${combat?'Ungoverned':'Armistice'}", "V/4.5", "v.o2/4.5", "STATE.master==='nav'?'NAV':'SCM'",
                  "total 61%", "quantum off"):
            self.assertNotIn(v, self.html, v)

    def test_filled_elements_start_without_numbers(self):
        for m in re.finditer(r'<\w+[^>]*\bid="([^"]+)"[^>]*>([^<]+)<', sc_slate.SLATE_BODY):
            self.assertFalse(re.search(r"\d", m.group(2)), m.group(1) + ": " + m.group(2))

    def test_deck_sends_through_csr(self):
        # keys post to CSR, which checks its own allowlist; the page never talks to the game
        self.assertIn("/api/telemetry/action", self.html)
        self.assertNotIn("not wired", self.html.lower())
        self.assertNotIn("TriggerGameAction", self.html)
        self.assertNotIn(":2942", self.html)

    def test_navs_list_stays_on_a_phone(self):
        # 2026-12-30: an old drawer rule moved NAV's missions, planets and markers off the side of a phone, a black area stayed
        self.assertIn(".mapp:not(.navmapp) .mapwrap.narrow .dist{transform:", self.html)
        self.assertNotIn(".mapp .mapwrap.narrow .dist", self.html)

    def test_page_actions_are_allowed_by_csr(self):
        import sc_stats
        acts = set(re.findall(r"act:'([A-Za-z_]+)'", sc_slate.SLATE_JS))
        acts |= set(re.findall(r"'(v_[a-z_]+)'", sc_slate.SLATE_JS))
        acts |= {"emote_" + e for e in re.search(r"const EMOTES=\[([^\]]+)\]", sc_slate.SLATE_JS).group(1)
                 .replace("'", "").split(",")}
        self.assertTrue(acts)
        self.assertEqual(acts - sc_stats.SLATE_ACTIONS, set())
        for gone in ("v_exit", "v_set_missile_mode", "MISSILES:"):
            self.assertNotIn(gone, sc_slate.SLATE_JS)

    def test_danger_keys_cover(self):
        js = sc_slate.SLATE_JS
        for k in ("eject:{", "destr:{", "emexit:{"):
            self.assertRegex(js, re.escape(k) + r"[^}]*kind:'guard'")
        self.assertIn("COVER_MS=4000", js)               # first tap opens the cover, second within 4 s sends
        self.assertIn("function guardTap", js)
        self.assertIn("sdflash", js + sc_slate.SLATE_CSS)
        self.assertIn("function sdCancel", js)

    def test_deck_per_ship_keys(self):
        for k in ("eject:{", "destr:{", "wings:{", "vtol:{", "qt:{", "seatEject('pilot')", "c.sys.selfDestruct"):
            self.assertIn(k, sc_slate.SLATE_JS, k)

    def test_auto_ping(self):
        js = sc_slate.SLATE_JS
        self.assertIn("AP_STEPS=[3000,2000,1000]", js)  # AUTO cycles 3 s, 2 s, 1 s
        self.assertIn("AP_MAX=600000", js)              # off after 10 min
        self.assertIn("seat!=='pilot'", js)             # pilot seat only
        import sc_slate_main
        self.assertIn("'auto','x-clock','REPEAT'", sc_slate_main.MAIN_JS)

    def test_no_mock_hooks(self):
        self.assertNotIn("(mock)", self.html.lower())

    def test_polls_live_and_ship(self):
        self.assertIn("/api/telemetry/live", self.html)
        self.assertIn("/api/telemetry/ship?c=", self.html)


def run_js(js):
    out = subprocess.run([shutil.which("node"), "-e", js], capture_output=True, text=True, timeout=30)
    if out.returncode:
        raise AssertionError(out.stderr)
    return out.stdout.strip()


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PlaceInTests(unittest.TestCase):
    def test_objective_names_a_map_place(self):
        js = sc_slate.SLATE_JS
        i = js.index("const STARMAP=")
        src = js[i:js.index("\n", i)] + "\n" + js[js.index("const PRANK"):js.index("function mtypeOf")]
        texts = ["Go to a Hurston Weapons Testing Site above Aberdeen", "Go to Everus Harbor above Hurston",
                 "Defeat Hostile Ships"]
        got = json.loads(run_js(src + "\nconsole.log(JSON.stringify(" + json.dumps(texts) + ".map(placeIn)))"))
        self.assertEqual(got, [["stanton", "Aberdeen"], ["stanton", "Everus Harbor"], None])


class SwitchOverTests(unittest.TestCase):
    def test_live_html_is_the_slate(self):
        import sc_stats
        h = sc_stats.LIVE_HTML()
        self.assertIn("KESTREL", h)
        self.assertNotIn("/*__FONTS__*/", h)
        self.assertNotIn("<title>CSR · Live</title>", h)

    def test_old_template_gone(self):
        import sc_stats
        self.assertFalse(hasattr(sc_stats, "LIVE_TEMPLATE"))


if __name__ == "__main__":
    unittest.main()


class NyxStarmapTests(unittest.TestCase):
    """QT points from the 5.0 game files (tools/build_starmap_points.py)."""

    def setUp(self):
        import json
        import re
        m = re.search(r"const STARMAP=(\{.*?\});\n", sc_slate.slate_html(), re.S)
        sm = json.loads(m.group(1))
        self.nyx = {r[0]: r for r in sm["nyx"]}
        self.sm = sm

    def test_transit_points_and_breakers(self):
        for n in ("Transit Point Glaciem Alpha", "Transit Point Glaciem Bravo", "Transit Point Glaciem Charlie",
                  "QV Breaker Station BRK-127", "QV Breaker Station BRK-608"):
            self.assertEqual(self.nyx[n][1], "station", n)
        self.assertEqual(self.nyx["QV Breaker Station"][1], "poi")
        self.assertEqual(self.nyx["QV Extraction Station"][1], "poi")

    def test_delta_is_at_nyx_1(self):
        # nyx1_l1 in the 5.0 system file, 28,438 km from the planet. A jump there from Nyx I took 4.7 s.
        a, b = self.nyx["Nyx I"], self.nyx["People's Service Station Delta"]
        self.assertAlmostEqual(((a[3] - b[3]) ** 2 + (a[4] - b[4]) ** 2) ** .5, .0284, places=3)
        # Nyx I to the Stanton Gateway: jumps measured 27.97 Gm
        g = self.nyx["Stanton Gateway"]
        self.assertAlmostEqual(((a[3] - g[3]) ** 2 + (a[4] - g[4]) ** 2) ** .5, 27.97, places=1)

    def test_gates_match_game_files(self):
        self.assertAlmostEqual(self.nyx["Pyro Gateway"][3], -12.0, places=2)
        self.assertAlmostEqual(self.nyx["Stanton Gateway"][4], -23.3827, places=2)

    def test_stanton_and_pyro_points(self):
        st = {r[0]: r for r in self.sm["stanton"]}
        py = {r[0]: r for r in self.sm["pyro"]}
        for n in ("CRU-L2", "CRU-L3"):
            self.assertEqual(st[n][1], "lstation", n)
        for k in (1, 2, 3, 5, 6):
            self.assertEqual(py["PYR%d-L1" % k][1], "lstation")
        self.assertTrue(any(r[0].startswith("Comm Array ") and r[1] == "poi" for r in self.sm["stanton"]))
        self.assertTrue(any(r[0].startswith("RMB-") and r[1] == "poi" for r in self.sm["pyro"]))

