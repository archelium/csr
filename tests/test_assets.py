"""Models and pictures from GitHub: ranges, checks, the folder on disk, being offline."""
import hashlib
import io
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_assets  # noqa: E402

PIECES = [b"a" * 50, b"bb" * 40, b"c" * 7, b"d" * 90]


class Answer(io.BytesIO):
    def __init__(self, body, first, status=206):
        super().__init__(body)
        self.status, self.headers = status, {"Content-Range": f"bytes {first}-{first + len(body) - 1}/999"}

    def geturl(self):
        return "https://release-assets.githubusercontent.com/signed"


class AssetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.body, blobs = b"", []
        for b in PIECES:
            blobs.append(["ships", len(self.body), len(b), hashlib.sha256(b).hexdigest()])
            self.body += b
        self.m = {"tag": "models-1", "packs": {"ships": {"file": "ships-x.bin", "size": len(self.body)}},
                  "items": {"mesh": {"drak_corsair": 0, "x": 1, "y": 2, "z": 3}}, "blobs": blobs}
        self.calls, self.fail, self.t, self.on = [], None, 100.0, True
        self.s = self.new()

    def new(self):
        return sc_assets.Store(self.m, self.tmp.name, self.open, lambda: self.on, lambda: self.t)

    def open(self, url, headers=None, timeout=20):
        a, b = map(int, headers["Range"][6:].split("-"))
        self.calls.append((url, a, b))
        if self.fail:
            raise self.fail
        return Answer(self.body[a:b + 1], a)

    def test_first_time_only(self):
        self.assertEqual(self.s.get("mesh", "DRAK_Corsair"), PIECES[0])
        self.assertEqual(self.calls, [("https://github.com/archelium/csr/releases/download/models-1/ships-x.bin", 0, 49)])
        self.assertEqual(self.new().get("mesh", "drak_corsair"), PIECES[0])
        self.assertEqual(len(self.calls), 1)

    def test_unknown_asks_nobody(self):
        self.assertIsNone(self.s.get("mesh", "nope"))
        self.assertIsNone(self.s.get("nope", "x"))
        self.assertIsNone(self.s.get("mesh", None))
        self.assertEqual(self.calls, [])

    def test_a_variant_gets_its_base_ship(self):
        self.m["items"] = {"mesh": {"rsi_constellation_phoenix": 0, "clda_env_armor_heavy_arms_01": 1}, "item-480": {"rsi_x": 2}}
        s = self.new()
        got = [s.find("mesh", k) for k in ("RSI_Constellation_Phoenix_Emerald", "RSI_Constellation_Phoenix", "RSI_Constellation_Aquila",
                                           "RSI_Constellation", "clda_env_armor_heavy_arms_01_01_02", "comp_powr_x_y_z", None)]
        self.assertEqual(got, [0, 0, None, None, None, None, None])
        self.assertIsNone(s.find("item-480", "rsi_x_y"))
        self.m["items"]["mesh"]["rsi_constellation_aquila_gs"] = 3
        self.assertEqual(self.new().find("mesh", "RSI_Constellation_Aquila"), 3)

    def test_the_signed_address_is_kept_for_a_while(self):
        self.s.get("mesh", "x")
        self.s.get("mesh", "y")
        self.assertIn("signed", self.calls[1][0])
        self.t += sc_assets.LINK_S + 1
        self.s.get("mesh", "z")
        self.assertIn("models-1", self.calls[2][0])

    def test_wrong_content_is_never_kept(self):
        self.body = self.body.replace(b"a", b"X")
        with self.assertRaises(sc_assets.Offline):
            self.s.get("mesh", "drak_corsair")
        self.assertFalse(os.path.exists(self.s.path(0)))

    def test_a_damaged_file_is_fetched_again(self):
        self.s.get("mesh", "x")
        with open(self.s.path(1), "wb") as fh:
            fh.write(b"short")
        self.assertEqual(self.s.get("mesh", "x"), PIECES[1])
        self.assertEqual(len(self.calls), 2)

    def test_offline_rests_then_tries_again(self):
        self.fail = urllib.error.URLError("no net")
        for _ in range(3):
            with self.assertRaises(sc_assets.Offline):
                self.s.get("mesh", "x")
        self.assertEqual(len(self.calls), 2)        # two tries, then rest
        self.fail = None
        self.t += sc_assets.REST_S + 1
        self.assertEqual(self.s.get("mesh", "x"), PIECES[1])

    def two_packs(self):
        """x stays in ships, z sits in a pack of its own"""
        self.m["packs"]["guns"] = {"file": "guns-x.bin", "size": 999}
        self.m["blobs"][3][0] = "guns"
        self.s = self.new()

    def http(self, code):
        return urllib.error.HTTPError("u", code, "no", {}, None)

    def test_a_missing_pack_stops_only_itself(self):
        for bad in (self.http(404), self.http(403), sc_assets.Wrong("no partial answer")):
            self.two_packs()
            self.calls.clear()
            self.fail = bad
            for _ in range(3):
                with self.assertRaises(sc_assets.Missing):
                    self.s.get("mesh", "z")
            self.assertEqual(len(self.calls), 2, bad)      # two tries, then only this pack rests
            self.fail = None
            for n in range(3):
                if os.path.exists(self.s.path(n)):
                    os.remove(self.s.path(n))
            self.assertEqual(self.s.get("mesh", "x"), PIECES[1])
            with self.assertRaises(sc_assets.Missing):
                self.s.get("mesh", "z")
        self.t += sc_assets.REST_S + 1
        self.assertEqual(self.s.get("mesh", "z"), PIECES[3])

    def test_no_connection_stops_everything(self):
        for bad in (urllib.error.URLError("no net"), TimeoutError(), self.http(500), self.http(429), self.http(408), sc_assets.sc_update.UpdateError("host")):
            self.two_packs()
            self.calls.clear()
            self.fail = bad
            for key in ("z", "x"):
                with self.assertRaises(sc_assets.Offline) as c:
                    self.s.get("mesh", key)
                self.assertNotIsInstance(c.exception, sc_assets.Missing)
            self.assertEqual(len(self.calls), 2, bad)

    def test_try_again_waits_for_nothing(self):
        for bad in (self.http(404), urllib.error.URLError("no net")):
            self.two_packs()
            self.fail = bad
            with self.assertRaises(sc_assets.Offline):
                self.s.get("mesh", "z")
            self.fail = None
            self.s.wake()
            self.assertEqual(self.s.get("mesh", "z"), PIECES[3])
            os.remove(self.s.path(3))

    def test_one_hiccup_is_not_offline(self):
        """tried again at once with a fresh address, and nothing else has to wait"""
        self.s.get("mesh", "x")
        real, bad = self.s.open, [urllib.error.URLError("reset")]

        def once(*a, **k):
            if bad:
                self.calls.append((a[0], 0, 0))
                raise bad.pop()
            return real(*a, **k)
        self.s.open = once
        self.assertEqual(self.s.get("mesh", "y"), PIECES[2])
        self.assertIn("signed", self.calls[1][0])
        self.assertIn("models-1", self.calls[2][0])
        self.assertEqual(self.s.get("mesh", "z"), PIECES[3])

    def test_switched_off_uses_only_what_is_here(self):
        self.s.get("mesh", "x")
        self.on = False
        self.assertEqual(self.s.get("mesh", "x"), PIECES[1])
        with self.assertRaises(sc_assets.Offline):
            self.s.get("mesh", "y")
        self.assertEqual(len(self.calls), 1)

    def test_ten_pages_one_download(self):
        gate, real = threading.Event(), self.open
        s = sc_assets.Store(self.m, self.tmp.name, lambda *a, **k: (gate.wait(5), real(*a, **k))[1])
        got = []
        ts = [threading.Thread(target=lambda: got.append(s.get("mesh", "z"))) for _ in range(10)]
        [t.start() for t in ts]
        gate.set()
        [t.join(10) for t in ts]
        self.assertEqual(got, [PIECES[3]] * 10)
        self.assertEqual(len(self.calls), 1)

    def test_many_at_once_join_neighbours(self):
        self.assertEqual(self.s.runs({3, 0, 2}), [[0], [2, 3]])
        self.s._fetch([2, 3])
        self.assertEqual([c[1:] for c in self.calls], [(130, 226)])
        self.assertEqual(set(sc_assets.listing(self.tmp.name)), {self.m["blobs"][n][3] for n in (2, 3)})

    def test_a_stopped_download_is_not_offline(self):
        with self.assertRaises(sc_assets.Stopped):
            self.s._fetch([0], lambda: True)
        self.assertEqual((self.s.rest, len(self.calls), os.path.exists(self.s.path(0))), (0.0, 1, False))

    def test_the_date_says_the_day_of_the_last_use(self):
        self.s.get("mesh", "x")
        p = self.s.path(1)
        for hours, new in ((2, False), (30, True)):
            old = time.time() - hours * 3600
            os.utime(p, (old, old))
            self.s.get("mesh", "x")
            self.assertEqual(os.stat(p).st_mtime - old > 60, new)

    def test_the_updater_ignores_the_models_release(self):
        import sc_update
        self.assertIsNone(sc_update.version_key("models-1"))

    def test_tidy_removes_only_pieces_no_list_names(self):
        keep, gone, young = "aa" + "1" * 62, "aa" + "2" * 62, "bb" + "3" * 62
        os.makedirs(os.path.join(self.tmp.name, "aa"))
        os.makedirs(os.path.join(self.tmp.name, "bb"))
        os.makedirs(os.path.join(self.tmp.name, "own"))
        names = {f"aa/{keep}.bin": 9, f"aa/{gone}.bin": 9, f"aa/{keep}.bin.12.34.tmp": 9, "aa/notes.txt": 9, f"bb/{gone}.bin": 9, f"bb/{young}.bin": 0, f"own/{gone}.bin": 9}
        for n, days in names.items():
            p = os.path.join(self.tmp.name, n)
            with open(p, "wb") as fh:
                fh.write(b"x" * 10)
            os.utime(p, (1e9 - days * 86400,) * 2)
        lists = [{"blobs": [["p", 0, 10, keep]]}, {"blobs": [["p", 0, 10, "0" * 64]]}]
        self.assertEqual(sc_assets.tidy(self.tmp.name, [lists[0], {}], now=1e9), (0, 0))      # a list could not be read
        self.assertEqual(sc_assets.tidy(self.tmp.name, lists, now=1e9), (2, 20))
        left = {n for n in names if os.path.exists(os.path.join(self.tmp.name, n))}
        self.assertEqual(set(names) - left, {f"aa/{gone}.bin", f"aa/{keep}.bin.12.34.tmp"})
        self.assertEqual(sc_assets.tidy(os.path.join(self.tmp.name, "missing"), lists), (0, 0))


class BuildTests(unittest.TestCase):
    def test_guns_and_ships_that_only_have_mounts(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
        import build_assets as B
        import gzip
        import json
        import sc_slate_meshes
        blob = gzip.compress(sc_slate_meshes.pack_mesh([0, 0, 0, 4095, 0, 0, 0, 4095, 0], [0, 1, 2], [1, 1, 1, 0, 0, 0]))
        with tempfile.TemporaryDirectory() as tmp:
            def write(name, body):
                p = os.path.join(tmp, name)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "wb") as fh:
                    fh.write(body if isinstance(body, bytes) else json.dumps(body).encode())
                return p
            write("guns/A_Cannon_S4.khm1.gz", blob)
            write("guns/groups.json", {"A_Cannon_S4": "A_Cannon_S4", "A_Cannon_S4_Gold": "A_Cannon_S4"})
            got = B.guns(os.path.join(tmp, "guns"))
            self.assertEqual((sorted(got), set(got.values())), (["gun_a_cannon_s4", "gun_a_cannon_s4_gold"], {blob}))
            mot = {"v": 1, "clips": [], "joints": [], "parts": [], "mounts": [{"port": "p"}]}
            for name, m in (("one", mot), ("two", {**mot, "mounts": []})):
                write(f"new/{name}.khm1.gz", blob)
                write(f"new/{name}.motion.json", m)
            write("new/aliases.json", {"same_ship": {}, "by_name": {}})
            _, move = B.ships(write("new/index.json", {"TEST_One": "new/one", "TEST_Two": "new/two"}))
            self.assertEqual(json.loads(gzip.decompress(move["test_one"]))["mounts"], [{"port": "p"}])
            self.assertNotIn("test_two", move)

    def test_a_gun_keeps_its_ending(self):
        s = sc_assets.Store({"items": {"mesh": {"gun_espr_ballisticcannon": 0}}}, "x")
        self.assertIsNone(s.find("mesh", "gun_espr_ballisticcannon_s5"))


if __name__ == "__main__":
    unittest.main()
