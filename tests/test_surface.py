"""5.0 surface places: Game.log's grid surrogate tracking lines, the career scan, the live log,
the live payload and the slate's SURFACE map."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_livelog  # noqa: E402
import sc_slate  # noqa: E402
import sc_stats  # noqa: E402

DAY = "2026-12-21"


def line(hms, body):
    return f"<{DAY}T{hms}Z> {body}\n"


NAMED = line("06:26:18.160", "SURROGATE enabling grid surrogate tracking for cluster_ht_a_compound_l_002_low "
                             "(Under Gap) (-6164.377980 656490.255346 -754321.233211) in grid of nyx1")
QUOTE = line("06:26:18.161", "SURROGATE enabling grid surrogate tracking for cluster_ht_a_xs_001_remote "
                             "(Devil's Vista) (-767307.344663 -265329.446875 -587918.871861) in grid of nyx1")
SECTOR = line("06:26:18.162", "SURROGATE enabling grid surrogate tracking for sector_ht_a_beach_001 "
                              "(Fenwick Territories) (2888.851214 673102.332822 -739545.910740) in grid of nyx1")
UNNAMED = line("06:26:19.000", "SURROGATE enabling grid surrogate tracking for cluster_ht_a_meteorite_probe_m_066 "
                               "(-172499.502198 -760466.944401 628939.673496) in grid of nyx1")
OTHER = line("06:30:00.000", "SURROGATE enabling grid surrogate tracking for cluster_ht_a_science_l_001_remote "
                             "(Rising Park) (100.0 200.0 1000000.0) in grid of stanton1")
NOT_A_PLACE = line("06:30:01.000", "SURROGATE enabling grid surrogate tracking for ship_carrack_01 "
                                   "(1.0 2.0 3.0) in grid of nyx1")
ALL = NAMED + QUOTE + SECTOR + UNNAMED + NAMED + OTHER + NOT_A_PLACE


def scan(text):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "Game.log")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(line("06:00:00.000", "Log started") + text + line("07:00:00.000", "end"))
        return sc_stats.scan_log(p)


class ParseTests(unittest.TestCase):
    def test_named(self):
        self.assertEqual(sc_livelog.surface_point(NAMED),
                         ("nyx1", "Under Gap", [-6164, 656490, -754321, "compound", True]))

    def test_unnamed_keys_by_code(self):
        g, k, p = sc_livelog.surface_point(UNNAMED)
        self.assertEqual((g, k, p[3], p[4]), ("nyx1", "cluster_ht_a_meteorite_probe_m_066", "meteorite", False))

    def test_sector_and_quote(self):
        self.assertEqual(sc_livelog.surface_point(SECTOR)[2][3], "sector")
        self.assertEqual(sc_livelog.surface_point(QUOTE)[1], "Devil's Vista")

    def test_only_clusters_and_sectors(self):
        self.assertIsNone(sc_livelog.surface_point(NOT_A_PLACE))
        self.assertIsNone(sc_livelog.surface_point(line("06:00:00.000", "[Notice] something else")))


class ScanTests(unittest.TestCase):
    def test_scan_collects_per_grid(self):
        s = scan(ALL)["surface"]
        self.assertEqual(sorted(s), ["nyx1", "stanton1"])
        self.assertEqual(sorted(s["nyx1"]), ["Devil's Vista", "Fenwick Territories", "Under Gap",
                                             "cluster_ht_a_meteorite_probe_m_066"])
        self.assertEqual(s["stanton1"]["Rising Park"], [100, 200, 1000000, "science", True])

    def test_parser_version(self):
        self.assertEqual(scan("")["_pv"], 31)
        self.assertEqual(scan("")["surface"], {})

    def test_build_merges_sessions(self):
        a, b = scan(NAMED), scan(UNNAMED + OTHER)
        quiet = [(sc_stats, n, lambda *x, **k: {}) for n in ("build_channel", "_bp_catalog_payload",
                                                              "_missions_payload", "cstep")]
        quiet += [(sc_stats.sc_tlm_stats, "load_index", lambda *x: {}),
                  (sc_stats.sc_tlm_stats, "attach", lambda sessions, idx: (sessions, []))]
        with mock.patch.object(sc_stats, "_SURFACE", {}), mock.patch.object(sc_stats, "XP", mock.Mock()):
            for t, n, v in quiet:
                p = mock.patch.object(t, n, v)
                p.start()
                self.addCleanup(p.stop)
            sc_stats.build_from_sessions([a, b])
            self.assertEqual(sorted(sc_stats._SURFACE["LIVE"]["nyx1"]), ["Under Gap", "cluster_ht_a_meteorite_probe_m_066"])
            self.assertIn("stanton1", sc_stats._SURFACE["LIVE"])


class ChannelTests(unittest.TestCase):
    """the PTU and the Tech Preview had other names for the same spots"""
    def s(self, chan, at, **pts):
        return {"channel": chan, "fp": [at], "surface": {"nyx1": {k.replace("_", " "): v for k, v in pts.items()}}}

    def test_channels_stay_apart(self):
        got = sc_stats.surface_by_channel([self.s("TP", "2026-10", New_Haven=[0, 0, 9, "habitation", True]),
                                           self.s("LIVE", "2026-12", Stone_Landings=[0, 0, 9, "habitation", True])])
        self.assertEqual({c: list(g["nyx1"]) for c, g in got.items()}, {"TP": ["New Haven"], "LIVE": ["Stone Landings"]})

    def test_a_renamed_place_keeps_the_latest_name(self):
        new, old = self.s("LIVE", "2027-01", B=[100, 0, 9, "science", True]), self.s("LIVE", "2026-12", A=[0, 0, 9, "science", True],
                          C=[0, 0, 9, "xs", True], D=[5000, 0, 9, "science", True])
        self.assertEqual(sorted(sc_stats.surface_by_channel([new, old])["LIVE"]["nyx1"]), ["B", "C", "D"])

    def test_unnamed_spots_side_by_side_stay(self):
        a = self.s("LIVE", "2026-12", m1=[0, 0, 9, "meteorite", False], m2=[50, 0, 9, "meteorite", False])
        self.assertEqual(len(sc_stats.surface_by_channel([a])["LIVE"]["nyx1"]), 2)

    def test_hotfix_uses_live_and_ptu_its_own(self):
        with mock.patch.object(sc_stats, "_SURFACE", {"LIVE": {"nyx1": {"L": [0, 0, 9, "xs", True]}}, "PTU": {"nyx1": {"P": [0, 0, 9, "xs", True]}}}):
            for now, want in ((("HOTFIX", ""), "L"), (("PTU", ""), "P"), (None, "L")):
                with mock.patch.object(sc_stats, "tlm_channel_now", lambda now=now: now):
                    self.assertEqual(list(sc_stats.surface_payload()["grids"]["nyx1"]), [want])
                    self.assertEqual(sc_stats.surface_payload()["marks"], want == "L")


class LogStateTests(unittest.TestCase):
    def test_live_log_collects(self):
        st = sc_livelog.LogState()
        for ln in ALL.splitlines():
            st.feed(ln)
        s = st.state()["surface"]
        self.assertEqual(len(s["nyx1"]), 4)
        self.assertEqual(s["nyx1"]["Under Gap"][3], "compound")
        st.reset()
        self.assertEqual(st.state()["surface"], {})


class PayloadTests(unittest.TestCase):
    def setUp(self):
        log = sc_livelog.LogState()
        for ln in (QUOTE + UNNAMED).splitlines():
            log.feed(ln)
        state = log.state()
        state["loadout"] = {}
        for target, attr, val in ((sc_livelog, "get_state", lambda *a, **k: json.loads(json.dumps(state))),
                                  (sc_stats, "tlm_channel_now", lambda: ("LIVE", "x")),
                                  (sc_stats, "_SURFACE", {"LIVE": {"nyx1": {"Under Gap": [-6164, 656490, -754321, "compound", True]}},
                                                          "TP": {"nyx1": {"Old Name": [1, 2, 3, "compound", True]}}}),
                                  (sc_stats, "_slate_last_ship", lambda snap: None)):
            p = mock.patch.object(target, attr, val)
            p.start()
            self.addCleanup(p.stop)

    def get(self, path="/api/telemetry/live"):
        return json.loads(sc_stats.tlm_api_get(path, lambda: {"state": "live", "snapshot": {}, "events": []},
                                               lambda: {}, lambda: None))

    def test_live_payload_has_surface(self):
        body = self.get()
        g = body["surface"]["grids"]["nyx1"]
        self.assertEqual(sorted(g), ["Devil's Vista", "Under Gap", "cluster_ht_a_meteorite_probe_m_066"])
        self.assertEqual(g["Under Gap"], [-6200, 656500, -754300, "compound", 1])   # 100 m
        self.assertNotIn("surface", body["log"])

    def test_same_revision_sends_no_grids(self):
        rev = self.get()["surface"]["rev"]
        body = self.get("/api/telemetry/live?sv=" + rev)
        self.assertEqual(body["surface"], {"rev": rev})
        self.assertIn("grids", self.get("/api/telemetry/live?sv=old")["surface"])


class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = sc_slate.slate_html()

    def test_surface_mode(self):
        self.assertIn(">SURFACE</button>", self.html)
        self.assertIn("function surfFollow(", self.html)
        self.assertIn('id="mapSurf"', self.html)
        self.assertIn('id="navSurf"', self.html)
        self.assertIn("function drawSurface(", self.html)
        self.assertIn("'sv'", self.html)

    def test_phone_clones_surface(self):
        import sc_slate_main      # without WebGL MAIN shows NAV's own maps
        self.assertIn("surf:'#mapSurf'", sc_slate_main.MAIN_JS)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class ProjectionTests(unittest.TestCase):
    def ll(self, *pts):
        fn = re.search(r"function surfLL\([^)]*\)\{[^\n]*\}", sc_slate.SLATE_JS).group(0)
        js = fn + "\nconsole.log(JSON.stringify(" + json.dumps(pts) + ".map(p=>surfLL(...p).map(v=>Math.round(v*1e6)/1e6))))"
        out = subprocess.run([shutil.which("node"), "-e", js], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_axes(self):
        got = self.ll([1e6, 0, 0], [0, 0, 1e6], [0, 0, -1e6], [0, 1e6, 0], [-1e6, 0, 0])
        self.assertEqual(got[0], [0, 0])
        self.assertEqual(got[1][1], 90)
        self.assertEqual(got[2][1], -90)
        self.assertEqual(got[3], [90, 0])
        self.assertEqual(abs(got[4][0]), 180)

    def test_real_point(self):
        lon, lat = self.ll([-6164.377980, 656490.255346, -754321.233211])[0]
        self.assertAlmostEqual(lon, 90.54, places=1)
        self.assertAlmostEqual(lat, -48.98, places=1)


if __name__ == "__main__":
    unittest.main()
