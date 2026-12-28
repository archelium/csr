"""How each server ran: stays out of the stream's debug info, their rows in the index and on the page."""
import os
import subprocess
import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_data  # noqa: E402
import sc_servers  # noqa: E402
import sc_slate_k2p  # noqa: E402
import sc_stats  # noqa: E402
import sc_telemetry as tlm  # noqa: E402
import sc_tlm_stats as st  # noqa: E402

EU, ASIA = "pub_euw1b_10000001_050", "pub_ape1a_10000001_010"


def flat(shard=EU, fps=30.0, ping=180.0, own=60.0, frame=16.0, gpu=5.0, cpu=5.0):
    d = {"shard_id": shard, "server.fps": fps, "server.max_frame_time_ms": 40.0, "network.ping_ms": ping, "fps": own,
         "frame_time_ms": frame, "gpu_ms": gpu, "main_thread_ms": cpu}
    return {"game.debug." + k: v for k, v in d.items() if v is not None}


def feed(parts):
    """parts: [(seconds, flat)] one after the other, 10 readings a second."""
    s, t = sc_servers.Stays(), 0.0
    for secs, f in parts:
        for _ in range(int(secs * 10)):
            s.step(t, (f or {}).get)
            t += .1
    return s


class StayTests(unittest.TestCase):
    def test_one_server(self):
        r = feed([(100, flat(fps=30.0)), (100, flat(fps=10.0, ping=200.0, cpu=15.0))]).result()
        self.assertEqual(len(r), 1)
        shard, t0, secs, avg, low, slow, ping, high, own, gpu, cpu, line = r[0]
        self.assertEqual((shard, t0, low, high, own, gpu), (EU, 0, 10.0, 200, 60, 0))
        self.assertAlmostEqual(secs, 200, delta=20)
        self.assertAlmostEqual(avg, 20, delta=1)
        self.assertAlmostEqual(slow, 50, delta=2)
        self.assertAlmostEqual(cpu, 50, delta=2)
        self.assertEqual((line[0], line[-1]), (30.0, 10.0))

    def test_another_shard_and_a_long_break_end_it(self):
        r = feed([(90, flat()), (90, flat(ASIA)), (130, None), (90, flat(ASIA))]).result()
        self.assertEqual([x[0] for x in r], [EU, ASIA, ASIA])

    def test_a_short_break_does_not(self):
        self.assertEqual(len(feed([(90, flat()), (20, None), (90, flat())]).result()), 1)

    def test_short_stays_and_other_ids_are_left_out(self):
        self.assertEqual(feed([(20, flat()), (90, flat("menu"))]).result(), [])

    def test_a_zero_is_left_out_by_the_stream(self):
        got = sc_servers.read(flat(fps=None).get)
        self.assertEqual(got[1], 0.0)
        self.assertIsNone(sc_servers.read({"game.debug.shard_id": EU}.get)[1])

    def test_a_recording_with_a_row_every_five_seconds(self):
        s = sc_servers.Stays()
        for t in range(0, 600, 5):
            s.step(float(t), flat(fps=20.0).get)
        self.assertAlmostEqual(s.result()[0][2], 600, delta=10)

    def test_the_line_stays_short(self):
        s = sc_servers.Stays()
        for t in range(0, 5 * 3600, 5):
            s.step(float(t), flat().get)
        self.assertLessEqual(len(s.result()[0][11]), sc_servers.POINTS)

    def test_live(self):
        s = feed([(90, flat(ASIA)), (100, flat(gpu=15.0))])
        now = s.live()
        self.assertEqual((now["shard"], now["avg"], now["slow"], now["hold"], now["servers"]), (EU, 30.0, 0, "gpu", 2))
        self.assertIsNone(sc_servers.Stays().live())

    def test_the_processor_is_named_only_while_it_holds_you_back(self):
        self.assertEqual(feed([(100, flat(cpu=15.0))]).live()["hold"], "cpu")
        self.assertEqual(feed([(100, flat(cpu=15.0)), (70, flat())]).live()["hold"], "")


class IndexTests(unittest.TestCase):
    def test_a_recording_has_its_stays(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        w = tlm.RecordingWriter(os.path.join(root, "r.jsonl.gz"), {"channel": "LIVE", "started": "2026-12-28T10:00:00", "groups": ["other"]}, "full", ["other"]) \
            if hasattr(tlm, "RecordingWriter") else None
        if w is None:
            self.skipTest("no writer")
        for t in range(0, 200):
            w.add(float(t), flat(fps=20.0 + t % 2), [])
        w.close()
        e = st.summarize(os.path.join(root, "r.jsonl.gz"))
        self.assertEqual([r[0] for r in e["servers"]], [EU])
        self.assertAlmostEqual(e["servers"][0][3], 20.5, delta=.2)
        old = {k: v for k, v in e.items() if k != "servers"}
        self.assertEqual(st._summarize_safe(os.path.join(root, "r.jsonl.gz"), dict(old, v=4, kept=1)), dict(e, kept=1))     # the quick way gives the same
        self.assertEqual(st._summarize_safe(os.path.join(root, "r.jsonl.gz"), {"empty": True, "v": 4}), {"empty": True, "v": st.SUMMARY_VERSION})
        self.assertEqual(st._summarize_safe(os.path.join(root, "r.jsonl.gz"), dict(old, v=6, kept=1)), dict(e, kept=1))     # 6 had the balance only
        kept = dict(e, v=5, servers=[["kept"]])
        self.assertEqual(st._summarize_safe(os.path.join(root, "r.jsonl.gz"), kept)["servers"], [["kept"]])                 # 5 had them already

    def test_rows_of_the_page(self):
        row = [EU, 60, 900, 21.0, 2.0, 30, 181, 240, 55, 10, 80, [21.0]]
        ses = {"start": datetime(2026, 12, 28, 9, 59), "dur": 7200, "channel": "LIVE", "patch": "5.0"}
        idx = {"a": {"channel": "LIVE", "started": "2026-12-28T10:00:00", "ended": "2026-12-28T11:00:00", "v": 5, "sum": {},
                     "servers": [row, ["pub_usw2a_10000001_020"] + row[1:], ["odd"] + row[1:]]}}
        got = sc_csr_data.servers(sc_stats, [ses], idx)
        self.assertEqual([r[:5] for r in got], [["2026-12-28T10:01:00", "5.0", "Europe", "050", 900], ["2026-12-28T10:01:00", "5.0", "US West", "020", 900]])
        self.assertIsNone(sc_csr_data.servers(sc_stats, [ses], {}))
        self.assertIsNone(sc_csr_data.servers(sc_stats, [ses], {"a": dict(idx["a"], servers=None)}))


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PopupTests(unittest.TestCase):
    def row(self, stay, shard=EU):
        js = sc_slate_k2p.K2P_JS if hasattr(sc_slate_k2p, "K2P_JS") else next(v for k, v in vars(sc_slate_k2p).items() if isinstance(v, str) and "function stayRow" in v)
        src = js[js.index("function stayText"):js.index("k2NetPop=(o=>()=>{o();const p=$('#k2netpop'),N=MODEL.net;if(!p||!N)return;")]
        out = subprocess.run(["node", "-e", src + f";console.log(stayRow({json.dumps(stay)},{json.dumps(shard)}))"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.stderr, "")
        return out.stdout.strip()

    def test_text(self):
        t = self.row({"shard": EU, "secs": 10500, "avg": 14.96, "low": .9, "slow": 51, "hold": "cpu", "servers": 2})
        for x in ("THIS SERVER, 2 H 55 MIN", "HELD BACK BY PROCESSOR", "15 fps", "1 fps", "51 %"):
            self.assertIn(x, t)

    def test_only_for_the_shard_you_are_on(self):
        self.assertEqual(self.row({"shard": ASIA, "secs": 5, "avg": 1, "low": 1, "slow": 0, "hold": "", "servers": 1}), "")
        self.assertEqual(self.row(None), "")


if __name__ == "__main__":
    unittest.main()
