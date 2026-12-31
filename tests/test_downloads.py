"""Settings > Downloads: what counts for which kind, what a removal and the limits take, and that nothing else is ever touched."""
import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT]
import sc_assets  # noqa: E402
import sc_csr_downloads  # noqa: E402
import sc_downloads as D  # noqa: E402
import sc_show  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")
MB = 1000 * 1000
DAY = 86400


class Answer(io.BytesIO):
    def __init__(self, body, first):
        super().__init__(body)
        self.status, self.headers = 206, {"Content-Range": f"bytes {first}-{first + len(body) - 1}/9"}

    def geturl(self):
        return "https://release-assets.githubusercontent.com/signed"


def make(tag, parts):
    """A list and the bytes of its packs. parts: {pack: [(name, key, bytes)]}"""
    m, body = {"tag": tag, "packs": {}, "items": {}, "blobs": []}, {}
    for pack, rows in parts.items():
        body[pack] = b""
        for name, key, b in rows:
            m["items"].setdefault(name, {})[key] = len(m["blobs"])
            m["blobs"].append([pack, len(body[pack]), len(b), hashlib.sha256(b).hexdigest()])
            body[pack] += b
        m["packs"][pack] = {"file": pack + ".bin", "size": len(body[pack])}
    return m, body


class Case(unittest.TestCase):
    """Two ships, one armor, one rifle, one component. t_all is used by everything, t_sa by ship A and the armor, t_a2 only by a paint of A."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = t.name
        self.dir = os.path.join(t.name, "models")
        self.pics, b1 = make("models-1", {"ships": [("mesh", "aegs_a", b"K" * 100)], "pics-ship-480": [("ship-480", "aegs_a", b"P" * 10), ("ship-480", "aegs_b", b"Q" * 10)]})
        self.show, b2 = make("show-1", {
            "ships-a": [("ship", "aegs_a", b"A" * 1000), ("ship", "aegs_b", b"B" * 2000)], "armor": [("armor", "core~m", b"C" * 300)],
            "hand": [("hand", "rifle", b"R" * 200)], "parts": [("hand", "cool_1", b"D" * 50)],
            "textures": [("tex", "t_all", b"1" * 40), ("tex", "t_sa", b"2" * 30), ("tex", "t_a2", b"3" * 20), ("tex", "t_b", b"4" * 60)],
            "armor-textures": [("tex", "t_c", b"5" * 70)], "paints-480": [("paint-480", "aegs_a~red", b"6" * 5)]})
        self.body = {k + ".bin": v for k, v in {**b1, **b2}.items()}
        self.show.update(paints={"aegs_a": [["Default", ""], ["Red", "Red"]]}, base={}, look={})
        sha = lambda name, key: self.show["blobs"][self.show["items"][name][key]][3][:16]
        self.use = {"tex": ["t_all", "t_sa", "t_a2", "t_b", "t_c"], "of": {sha("ship", "aegs_a"): [0, 1, 2], sha("ship", "aegs_b"): [0, 3], sha("armor", "core~m"): [0, 1, 4],
                    sha("hand", "rifle"): [0], sha("hand", "cool_1"): [0]}, "look": {sha("ship", "aegs_a"): {"Default": [0, 1]}, sha("ship", "aegs_b"): {"Default": [0, 3]}}}
        self.saved, self.game, self.calls, self.mine, self.down = {}, False, [], [], None
        self.lib = self.new()

    def new(self):
        a = sc_assets.Store(self.pics, self.dir, self.open)
        b = sc_show.Store(self.show, self.dir, self.open)
        lib = D.Library(a, b, self.dir, load=lambda: self.saved, save=self.keep, running=lambda: self.game, ships=lambda: self.mine, use=self.use)
        lib._rest = lambda s: time.sleep(.002)
        self.addCleanup(lib.stop)
        return lib

    def keep(self, s):
        self.saved = s
        return True

    def open(self, url, headers=None, timeout=20):
        if "signed" in url:                       # every pack again from its own address
            raise urllib.error.URLError("old")
        a, b = map(int, headers["Range"][6:].split("-"))
        self.calls.append((url.rsplit("/", 1)[1], a, b))
        if self.down:
            raise self.down
        return Answer(self.body[url.rsplit("/", 1)[1]][a:b + 1], a)

    def fetch(self, *names):
        for name, key in names:
            for st in self.lib.stores:
                st.links.clear()
                if st.find(name, key) is not None:
                    st.get(name, key)

    def bring(self, kind):
        """start() and wait"""
        for st in self.lib.stores:
            st.links = type("No", (dict,), {"__setitem__": lambda *a: None})()
        r = self.lib.start(kind)
        self.wait()
        return r

    def wait(self):
        for _ in range(3000):
            if self.lib.thread is None:
                return
            time.sleep(.002)
        self.fail("the download never ended")

    def path(self, name, key):
        st = next(s for s in self.lib.stores if s.find(name, key) is not None)
        return st.path(st.find(name, key))

    def there(self, name, key):
        return os.path.isfile(self.path(name, key))

    def age(self, days, *names):
        for name, key in names:
            t = time.time() - days * DAY
            os.utime(self.path(name, key), (t, t))
        self.lib.young.clear()

    def rows(self):
        self.lib.have = None
        return self.lib.state()["rows"]


class Counting(Case):
    def test_everything_belongs_somewhere(self):
        r = self.rows()
        self.assertEqual({k: v["of"] for k, v in r.items()}, {"ships": 3150, "armor": 440, "fps": 240, "guns": 90, "pictures": 25, "kestrel": 100, "mine": 0})
        self.assertEqual({v["have"] for v in r.values()}, {0})
        self.assertFalse(any(v["full"] for v in r.values()))

    def test_a_shared_texture_counts_for_both_and_once_in_the_bar(self):
        self.fetch(("ship", "aegs_a"), ("tex", "t_all"), ("tex", "t_sa"))
        r = self.rows()
        self.assertEqual((r["ships"]["have"], r["armor"]["have"]), (1070, 0))          # no armor here, so none of it is armor's
        self.fetch(("armor", "core~m"), ("tex", "t_c"))
        r, s = self.rows(), self.lib.state()
        self.assertEqual((r["ships"]["have"], r["armor"]["have"], r["armor"]["full"]), (1070, 440, True))
        self.assertEqual((s["used"], sum(s["bar"].values()), s["bar"]["armor"]), (1440, 1440, 370))

    def test_my_ships(self):
        self.mine = ["AEGS_A", "aegs_a", "", "nothing_x"]
        self.assertEqual(self.rows()["mine"]["of"], 1000 + 40 + 30 + 10)          # model, textures of the factory paint, picture
        self.assertEqual(self.lib.state()["ships"], 2)
        self.bring("mine")
        r = self.rows()["mine"]
        self.assertEqual((r["have"], r["full"], self.there("tex", "t_a2"), self.there("ship", "aegs_b")), (1080, True, False, False))

    def test_a_ship_with_a_paint_of_its_own(self):
        n = self.show["items"]["ship"]["aegs_a"]
        self.show["items"]["ship"]["aegs_a_red"] = n
        self.show.update(base={"aegs_a_red": "aegs_a"}, look={"aegs_a_red": "Red"})
        self.use["look"][self.show["blobs"][n][3][:16]]["Red"] = [0, 2]
        self.mine = ["aegs_a_red"]
        self.assertEqual(self.rows()["mine"]["of"], 1000 + 40 + 30 + 20 + 10 + 5)       # also the paint's texture and picture

    def test_a_damaged_or_strange_file_does_not_count(self):
        self.fetch(("ship", "aegs_a"))
        with open(self.path("ship", "aegs_a"), "wb") as fh:
            fh.write(b"short")
        self.assertEqual(self.rows()["ships"]["have"], 0)

    def test_without_the_list_of_textures(self):
        self.use = {}
        self.lib = self.new()
        self.fetch(("ship", "aegs_a"), ("tex", "t_all"))
        self.assertEqual(self.rows()["ships"]["have"], 1040)
        self.assertEqual(self.lib.remove("ships")["bytes"], 1040)


class Removing(Case):
    def test_a_kind_goes_and_the_rest_stays(self):
        self.fetch(("ship", "aegs_a"), ("tex", "t_all"), ("tex", "t_sa"), ("tex", "t_a2"), ("mesh", "aegs_a"), ("ship-480", "aegs_a"))
        r = self.rows()["ships"]
        got = self.lib.remove("ships")
        self.assertEqual((got["files"], got["bytes"], got["in_use"], r["frees"]), (4, 1090, 0, 1090))
        self.assertTrue(self.there("mesh", "aegs_a") and self.there("ship-480", "aegs_a"))
        self.assertEqual(self.lib.state()["used"], 110)
        self.fetch(("ship", "aegs_a"))              # opened again: downloaded again
        self.assertTrue(self.there("ship", "aegs_a"))

    def test_a_model_that_stays_keeps_its_textures(self):
        self.fetch(("ship", "aegs_a"), ("tex", "t_all"), ("tex", "t_sa"), ("tex", "t_a2"), ("hand", "rifle"))
        self.lib.remove("ships")
        self.assertEqual([self.there("tex", t) for t in ("t_all", "t_sa", "t_a2")], [True, False, False])
        self.assertEqual(self.rows()["ships"]["have"], 0)

    def test_a_complete_kind_and_one_on_purpose_keep_theirs(self):
        self.fetch(("ship", "aegs_a"), ("tex", "t_all"), ("tex", "t_sa"), ("tex", "t_c"), ("armor", "core~m"))
        self.assertTrue(self.rows()["armor"]["full"])
        self.lib.remove("ships")
        self.assertTrue(self.there("tex", "t_sa"))
        os.remove(self.path("armor", "core~m"))     # not complete, no model, but asked for
        self.saved = {"kept": ["armor"]}
        self.fetch(("ship", "aegs_a"))
        self.lib.remove("ships")
        self.assertEqual((self.there("ship", "aegs_a"), self.there("tex", "t_sa")), (False, True))

    def test_my_ships_stay_when_they_were_asked_for(self):
        self.mine = ["aegs_a"]
        self.bring("mine")
        self.fetch(("ship", "aegs_b"), ("tex", "t_b"), ("tex", "t_a2"))
        self.lib.remove("ships")
        self.assertEqual([self.there("ship", s) for s in ("aegs_a", "aegs_b")] + [self.there("tex", "t_b")], [True, False, False])
        self.assertEqual(self.lib.remove("mine")["in_use"], 0)
        self.assertEqual((self.rows()["mine"]["have"], self.there("ship", "aegs_a"), self.there("tex", "t_all"), self.saved), (0, False, False, {}))

    def test_my_ships_are_part_of_all_ships(self):
        self.mine = ["aegs_a"]
        self.bring("ships")
        r = self.rows()
        self.assertEqual((r["mine"]["have"], r["mine"]["frees"]), (1070, 0))
        self.lib.remove("ships")
        self.assertFalse(self.there("ship", "aegs_a"))

    def test_all(self):
        self.bring("all")
        self.assertTrue(self.lib.state()["full"])
        got = self.lib.remove("all")
        self.assertEqual((got["bytes"], self.lib.state()["used"], self.saved), (sum(len(b) for b in self.body.values()), 0, {}))

    def test_a_file_in_use_is_counted(self):
        self.fetch(("ship", "aegs_a"), ("ship", "aegs_b"))
        real = os.remove
        with mock.patch.object(sc_assets.os, "remove", lambda p: (_ for _ in ()).throw(PermissionError()) if p == self.path("ship", "aegs_a") else real(p)):
            got = self.lib.remove("ships")
        self.assertEqual((got["files"], got["in_use"], self.lib.state()["rows"]["ships"]["have"]), (1, 1, 1000))

    @unittest.skipUnless(os.name == "nt", "Windows keeps open files")
    def test_an_open_file(self):
        self.fetch(("ship", "aegs_a"))
        with open(self.path("ship", "aegs_a"), "rb"):
            self.assertEqual(self.lib.remove("ships")["in_use"], 1)

    def test_what_is_being_fetched_stays(self):
        self.fetch(("ship", "aegs_a"))
        st = self.lib.stores[1]
        st.busy[st.find("ship", "aegs_a")] = threading.Event()
        self.assertEqual(self.lib.remove("ships")["in_use"], 1)
        self.assertTrue(self.there("ship", "aegs_a"))

    def test_an_unknown_kind(self):
        self.fetch(("ship", "aegs_a"))
        for k in ("", "..", None, "tex", 3):
            self.assertIsNone(self.lib.remove(k))
        self.assertTrue(self.there("ship", "aegs_a"))


class Foreign(Case):
    """Nothing outside CSR-data\\models and nothing unknown in it is ever deleted."""

    def snapshot(self):
        return {os.path.relpath(os.path.join(d, f), self.root) for d, _, L in os.walk(self.root) for f in L}

    def put(self, *parts):
        p = os.path.join(self.root, *parts)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(b"mine")
        os.utime(p, (1e9, 1e9))
        return os.path.relpath(p, self.root)

    def test_foreign_files_survive_everything(self):
        sha = self.show["blobs"][0][3]
        mine = {self.put("csr_archive.json"), self.put("csr_loadouts.json"), self.put("models", "notes.txt"), self.put("models", sha[:2], "notes.txt"), self.put("models", sha[:2], sha + ".bin.bak"),
                self.put("models", "ab", "ab" + "0" * 62 + ".bin"), self.put("models", "zz", sha + ".bin"), self.put("models", sha + ".bin"), self.put("telemetry", sha[:2], sha + ".bin")}
        self.bring("all")
        for kind in D.KINDS + ("mine", "all"):
            self.lib.remove(kind)
        self.saved = {"limit": 500, "days": 30}
        self.lib.housekeep()
        self.assertEqual(self.snapshot(), mine)

    def test_names_that_are_no_hash(self):
        out = self.put("x.bin")
        for name in ("../x", "..\\x", "x", "", None, "A" * 64, "a" * 63, "../" + "a" * 61, "a" * 64 + "\n", os.path.join(self.root, "x")):
            self.assertIsNone(sc_assets.remove(self.dir, name))
        self.assertEqual(self.snapshot(), {out})

    def test_a_list_with_a_path_in_it(self):
        out = self.put("x.bin")
        self.show["blobs"][0][3] = "../../x"
        self.lib = self.new()
        self.lib.have = set(range(len(self.lib.x["sha"])))
        self.lib._delete(range(len(self.lib.x["sha"])))
        self.assertEqual(self.snapshot(), {out})

    def test_a_folder_named_like_a_piece(self):
        p = self.path("ship", "aegs_a")
        os.makedirs(p)
        inside = self.put(os.path.relpath(os.path.join(p, "keep.txt"), self.root))
        self.assertEqual(self.rows()["ships"]["have"], 0)
        self.lib._delete([0, 1, 2, 3, 4])
        self.assertIsNone(sc_assets.remove(self.dir, self.show["blobs"][0][3]))
        self.assertIn(inside, self.snapshot())

    @unittest.skipUnless(os.name == "nt", "junctions are Windows")
    def test_a_junction_is_not_followed(self):
        sha = self.show["blobs"][0][3]
        self.put("elsewhere", sha + ".bin")
        real = os.path.join(self.root, "elsewhere", sha + ".bin")
        with open(real, "wb") as fh:
            fh.write(b"A" * 1000)
        os.utime(real, (1e9, 1e9))
        os.makedirs(self.dir)
        link = os.path.join(self.dir, sha[:2])
        subprocess.run(["cmd", "/c", "mklink", "/J", link, os.path.dirname(real)], check=True, capture_output=True)
        self.addCleanup(lambda: os.path.isdir(link) and os.rmdir(link))
        self.assertTrue(os.path.isfile(os.path.join(link, sha + ".bin")))
        self.assertEqual(sc_assets.listing(self.dir), {})
        self.assertIsNone(sc_assets.remove(self.dir, sha))
        self.lib.remove("all")
        self.assertEqual(sc_assets.tidy(self.dir, [{"blobs": [["p", 0, 1, "0" * 64]]}]), (0, 0))
        self.assertTrue(os.path.isfile(real))


class Limits(Case):
    def setUp(self):
        super().setUp()
        self.p = [mock.patch.object(D, "MB", 1), mock.patch.object(D, "LIMITS", (None, 60, 500, 1500, 2500, 3300))]
        for p in self.p:
            p.start()
            self.addCleanup(p.stop)

    A = [("ship", "aegs_a"), ("ship", "aegs_b"), ("armor", "core~m"), ("hand", "rifle"), ("hand", "cool_1")]

    def test_the_longest_unused_goes_first(self):
        self.fetch(*self.A)
        for d, a in zip((5, 9, 3, 2, 1), self.A):
            self.age(d, a)
        self.saved = {"limit": 1500}
        self.lib.housekeep()
        self.assertEqual([self.there(*a) for a in self.A], [False, False, True, True, True])        # b, then a: 1550 is still too much

    def test_nothing_young(self):
        self.fetch(*self.A)
        self.saved = {"limit": 60}
        self.assertEqual(self.lib.housekeep()["files"], 0)
        self.age(1, ("ship", "aegs_a"), ("armor", "core~m"))
        self.fetch(("armor", "core~m"))            # used right now
        self.lib.housekeep()
        self.assertEqual([self.there(*a) for a in self.A], [False, True, True, True, True])

    def test_on_purpose_goes_last(self):
        self.bring("ships")
        old, new = ("ship-480", "aegs_a"), ("armor", "core~m")
        self.fetch(old, new)
        self.age(50, *self.A[:2], *[("tex", t) for t in ("t_all", "t_sa", "t_a2", "t_b")])
        self.age(1, old)
        self.saved["limit"] = 1500
        self.lib.housekeep()
        self.assertEqual([self.there(*a) for a in self.A[:2] + [old, new]], [True, True, False, True])     # the armor is young: the ships stay
        self.age(1, new)
        self.lib.housekeep()
        self.assertFalse(self.there(*new))
        self.assertLessEqual(self.lib.state()["used"], 1500)

    def test_no_limit_takes_nothing(self):
        self.fetch(*self.A)
        self.age(900, *self.A)
        self.assertIsNone(self.lib.housekeep())
        self.assertEqual(self.lib.too_much(0, self.lib.here(), {}), [])

    def test_a_download_that_cant_fit_is_refused_before_it_starts(self):
        self.saved = {"limit": 500}
        self.assertFalse(self.bring("ships")["ok"])
        s = self.lib.state()
        self.assertEqual((s["error"], s["queue"], self.calls, self.saved), ({"why": "limit", "need": 3150}, [], [], {"limit": 500}))
        self.assertTrue(self.bring("armor")["ok"])
        self.assertIsNone(self.lib.state()["error"])
        self.assertFalse(self.bring("fps")["ok"])                       # with the armor it is too much
        self.assertTrue(self.there("armor", "core~m"))

    def test_a_download_makes_room(self):
        self.fetch(("ship", "aegs_b"))
        self.age(4, ("ship", "aegs_b"))
        self.saved = {"limit": 500}
        self.bring("armor")
        self.assertTrue(self.lib.over.is_set())
        self.lib.housekeep(False)
        self.assertEqual((self.there("ship", "aegs_b"), self.rows()["armor"]["full"]), (False, True))

    def test_the_days(self):
        self.bring("armor")
        self.fetch(("ship", "aegs_a"), ("ship", "aegs_b"))
        self.age(31, ("ship", "aegs_a"), ("armor", "core~m"))
        self.age(29, ("ship", "aegs_b"))
        self.saved["days"] = 30
        self.lib.housekeep()
        self.assertEqual([self.there(*a) for a in self.A[:3]], [False, True, True])                 # armor is there on purpose

    def test_a_smaller_limit_asks_first(self):
        self.fetch(*self.A)
        self.age(3, *self.A)
        self.age(4, ("ship", "aegs_b"))
        self.assertEqual(self.lib.set({"limit": 2500}), {"ok": False, "ask": 2000})
        self.assertEqual((self.saved, self.there("ship", "aegs_b")), ({}, True))
        got = self.lib.set({"limit": 2500}, sure=True)
        self.assertEqual((got["ok"], got["bytes"], self.saved), (True, 2000, {"limit": 2500}))
        self.assertEqual(self.lib.set({"limit": None})["ok"], True)
        self.assertEqual(self.saved, {})
        self.assertEqual(self.lib.set({"days": 30}), {"files": 0, "bytes": 0, "in_use": 0, "ok": True})

    def test_wrong_choices(self):
        for bad in ({}, None, [], {"limit": 7}, {"limit": True}, {"limit": "500"}, {"days": 1}, {"pause": 1}, {"kept": ["ships"]}, {"limit": 500, "days": -1}):
            self.assertFalse(self.lib.set(bad)["ok"], bad)
        self.assertEqual(self.saved, {})


class Fetching(Case):
    def test_a_kind_and_what_it_shares(self):
        self.bring("armor")
        self.assertEqual({k for k in ("t_all", "t_sa", "t_a2", "t_b", "t_c") if self.there("tex", k)}, {"t_all", "t_sa", "t_c"})
        self.assertEqual((self.rows()["armor"]["full"], self.saved), (True, {"kept": ["armor"]}))
        self.calls.clear()
        self.bring("armor")
        self.assertEqual(self.calls, [])

    def test_progress(self):
        """the run of 4 MB that is under way counts, a shared piece once"""
        self.assertIsNone(self.lib.state()["run"])
        need = lambda k: self.lib.x["need"][k]
        self.lib.queue, self.lib.batch = ["armor", "guns"], ["armor", "guns"]
        p = self.lib.state()["run"]
        self.assertEqual((p["kind"], p["got"], p["speed"], p["left"]), ("armor", 0, None, None))
        self.assertEqual(p["of"], self.lib.bytes(need("armor") | need("guns")))
        self.assertLess(p["of"], p["kinds"]["armor"]["of"] + p["kinds"]["guns"]["of"])
        st = self.lib.stores[1]
        self.lib.at, st.coming["armor", 0] = (st, "armor", 0), (100, 300)
        self.lib.flow.append((time.monotonic() - 10, 0))
        p = self.lib.state()["run"]
        self.assertEqual((p["got"], p["kinds"]["armor"]["got"], p["kinds"]["guns"]["got"]), (100, 100, 0))
        self.assertAlmostEqual(p["speed"], 10, delta=1)
        self.assertAlmostEqual(p["left"], (p["of"] - 100) / 10, delta=5)
        self.assertIsNone(p["kinds"]["guns"]["left"])
        self.lib.flow[0] = (time.monotonic() - 3, 0)
        p = self.lib.state()["run"]
        self.assertEqual((p["speed"] > 0, p["left"]), (True, None))         # too early to tell
        self.lib.paused = True
        self.assertIsNone(self.lib.state()["run"]["speed"])
        self.lib.queue = []

    def test_progress_of_a_real_one(self):
        seen, tick = [], self.lib._tick
        self.lib._tick = lambda: (tick(), seen.append(self.lib.state()["run"]))[0]
        self.bring("all")
        got = [p["got"] for p in seen if p]
        self.assertEqual(got, sorted(got))                      # never back
        self.assertEqual(len({p["of"] for p in seen if p}), 1)  # a kind that is done stays in the whole
        self.assertEqual(self.lib.brought, self.lib.state()["used"])
        self.assertIsNone(self.lib.state()["run"])

    def test_an_error_keeps_the_bar_and_try_again_goes_on(self):
        self.fetch(("armor", "core~m"))
        self.down = urllib.error.URLError("no net")
        for st in self.lib.stores:
            st.links = type("No", (dict,), {"__setitem__": lambda *a: None})()
        self.lib.start("armor")
        self.lib.start("guns")
        self.wait()
        p = self.lib.state()
        self.assertEqual((p["queue"], p["error"], p["run"]["kind"], p["run"]["broke"], p["run"]["speed"]), ([], {"why": "offline"}, "armor", True, None))
        self.assertGreaterEqual(p["run"]["got"], 300)
        self.down = None
        for st in self.lib.stores:
            st.failed = {} if isinstance(getattr(st, "failed", None), dict) else getattr(st, "failed", None)
        self.assertTrue(self.bring("again")["ok"])
        rows = self.rows()
        self.assertEqual((rows["armor"]["full"], rows["guns"]["full"], self.lib.state()["run"]), (True, True, None))      # the one that waited too
        self.assertFalse(self.lib.start("again")["ok"])
        used = self.lib.state()["used"]
        self.lib.broke, self.lib.error = "armor", {"why": "offline"}
        self.lib.stop("all")                                    # the ×: put away, what is here stays
        p = self.lib.state()
        self.assertEqual((p["run"], p["error"], p["used"]), (None, None, used))
        self.lib.broke = "armor"
        self.lib.remove("armor")
        self.assertIsNone(self.lib.state()["run"])

    def test_stop_the_first_of_two(self):
        """all together counts what is left, the other one goes on"""
        self.lib._work = lambda: None
        self.lib.start("armor")
        self.lib.start("guns")
        self.lib.stop("armor")
        p = self.lib.state()["run"]
        self.assertEqual((p["kind"], list(p["kinds"]), p["of"]), ("guns", ["guns"], self.lib.bytes(self.lib.x["need"]["guns"])))
        self.lib.stop()

    def test_it_goes_on_where_it_stopped(self):
        self.fetch(("ship", "aegs_b"))
        self.calls.clear()
        self.bring("ships")
        self.assertNotIn(("ships-a.bin", 1000, 2999), self.calls)
        self.assertTrue(self.rows()["ships"]["full"])

    def test_one_connection_at_a_time(self):
        now, most, real = [0], [0], self.open

        def slow(*a, **k):
            now[0] += 1
            most[0] = max(most[0], now[0])
            time.sleep(.003)
            now[0] -= 1
            return real(*a, **k)
        for st in self.lib.stores:
            st.open = slow
        self.lib.start("ships")
        self.lib.start("armor")
        self.bring("all")
        self.assertEqual((most[0], self.lib.state()["full"]), (1, True))

    def hold(self):
        """Every request waits until the gate opens."""
        gate, asked, real = threading.Event(), threading.Event(), self.open

        def wait(*a, **k):
            asked.set()
            gate.wait(5)
            return real(*a, **k)
        for st in self.lib.stores:
            st.open = wait
        return gate, asked

    def test_stop(self):
        gate, asked = self.hold()
        self.lib.start("ships")
        self.lib.start("armor")
        self.assertTrue(asked.wait(5))
        self.assertEqual((self.lib.state()["queue"], self.saved["kept"]), (["ships", "armor"], ["ships", "armor"]))
        self.lib.stop("ships")
        self.assertEqual((self.lib.state()["queue"], self.saved), (["armor"], {"kept": ["armor"]}))
        self.lib.stop()
        self.assertEqual(self.lib.state()["queue"], [])
        gate.set()
        self.wait()
        self.assertEqual((self.lib.state()["used"], self.lib.error, self.saved), (0, None, {}))      # the piece on its way is not kept

    def test_remove_stops_it_first(self):
        gate, asked = self.hold()
        self.lib.start("ships")
        asked.wait(5)
        self.lib.remove("ships")
        gate.set()
        self.wait()
        self.assertEqual((self.lib.state()["used"], self.saved), (0, {}))

    def test_offline(self):
        self.down = urllib.error.URLError("no net")
        self.lib.start("ships")
        self.lib.start("armor")
        self.wait()
        s = self.lib.state()
        self.assertEqual((s["error"], s["queue"], len(self.calls)), ({"why": "offline"}, [], 6))         # three times two tries, then rest
        self.down = None
        self.assertTrue(self.bring("ships")["ok"])
        self.assertIsNone(self.lib.state()["error"])

    def test_a_missing_pack_stops_only_itself(self):
        real = self.open

        def some(url, *a, **k):
            if url.endswith("/ships-a.bin"):
                raise urllib.error.HTTPError(url, 404, "no", {}, None)
            return real(url, *a, **k)
        for st in self.lib.stores:
            st.open = some
        self.lib.start("ships")
        self.bring("armor")
        s = self.lib.state()
        self.assertEqual((s["error"], s["queue"]), ({"why": "missing"}, []))
        self.assertFalse(self.there("ship", "aegs_a"))
        self.assertTrue(self.there("tex", "t_b"))            # the rest of the ships
        self.assertTrue(self.rows()["armor"]["full"])
        for st in self.lib.stores:
            st.open = real
            st.wake()
        self.bring("ships")
        self.assertEqual((self.lib.state()["error"], self.rows()["ships"]["full"]), (None, True))

    def test_it_waits_while_the_game_runs(self):
        self.game = True
        self.lib.start("armor")
        for _ in range(500):
            if self.lib.paused:
                break
            time.sleep(.002)
        self.assertEqual((self.lib.state()["paused"], self.calls), (True, []))
        self.fetch(("hand", "rifle"))                  # what a page needs comes anyway
        self.assertTrue(self.there("hand", "rifle"))
        self.game = False
        self.wait()
        self.assertEqual((self.lib.state()["paused"], self.there("armor", "core~m")), (False, True))

    def test_stop_while_paused(self):
        self.game = True
        self.lib.start("armor")
        self.lib.stop("armor")
        self.wait()
        self.assertEqual((self.calls, self.lib.state()["paused"]), ([], False))

    def test_no_pause_when_switched_off_or_unknown(self):
        self.game, self.saved = True, {"pause": False}
        self.bring("armor")
        self.assertTrue(self.there("armor", "core~m"))
        self.game, self.saved = None, {}
        self.bring("fps")
        self.assertTrue(self.there("hand", "rifle"))

    def test_no_space(self):
        with mock.patch.object(D.Library, "space", lambda s: (100, "C:")):
            self.assertFalse(self.lib.start("ships")["ok"])
            self.assertEqual((self.lib.state()["error"]["why"], self.calls), ("space", []))

    def test_a_disk_that_keeps_nothing_ends_it(self):
        with mock.patch.object(sc_assets.sc_update, "_retry", side_effect=OSError("full")):
            self.bring("ships")
        self.assertEqual((self.lib.state()["error"], len(self.calls)), ({"why": "space"}, 1))

    def test_the_button_works_with_download_when_needed_off(self):
        for st in self.lib.stores:
            st.enabled = lambda: False
        self.bring("armor")
        self.assertTrue(self.there("armor", "core~m"))


class Everybody(Case):
    def test_defaults_change_nothing(self):
        for saved in (None, {}, [], "x", {"limit": 7, "days": "30", "kept": 5, "pause": None}):
            s = D.settings(saved)
            self.assertEqual((s["limit"], s["days"], s["pause"], s["kept"]), (None, None, True, []))
        self.fetch(("ship", "aegs_a"), ("mesh", "aegs_a"))
        self.age(2000, ("ship", "aegs_a"), ("mesh", "aegs_a"))
        self.assertIsNone(self.lib.housekeep())
        self.assertEqual((self.lib.state()["used"], self.saved, self.lib.state()["queue"]), (1100, {}, []))

    def test_files_that_come_and_go_by_hand(self):
        self.fetch(("ship", "aegs_a"))
        self.assertEqual(self.lib.state()["used"], 1000)
        os.remove(self.path("ship", "aegs_a"))
        self.lib.scanned -= 60
        self.assertEqual(self.lib.state()["used"], 0)


class Endpoints(Case):
    def setUp(self):
        super().setUp()
        self.cfg = {"live_path": "x", "models": False}
        for name, new in {"load_config": lambda: json.loads(json.dumps(self.cfg)), "save_config": self.config, "_config_for_update": lambda: json.loads(json.dumps(self.cfg)),
                          "_sc_process_running": lambda: False}.items():
            p = mock.patch.object(sc_stats, name, new)
            p.start()
            self.addCleanup(p.stop)
        with mock.patch.object(sc_assets, "_manifest", lambda: self.pics), mock.patch.object(sc_show, "_manifest", lambda: self.show):
            self.lib = sc_stats.downloads_setup(self.dir)
        self.lib.use = self.use
        self.addCleanup(self.lib.stop)
        self.addCleanup(lambda: (setattr(sc_assets, "_STORE", None), setattr(sc_show, "_STORE", None), setattr(D, "_LIBRARY", None), sc_stats._MY_SHIPS.clear()))
        for st in self.lib.stores:
            st.open = self.open
            st.links = type("No", (dict,), {"__setitem__": lambda *a: None})()

    def config(self, c):
        self.cfg = c
        return True

    def post(self, what, **body):
        return sc_stats.models_post(what, json.dumps(body))

    def test_state(self):
        s = json.loads(json.dumps(sc_stats.models_state()))
        self.assertEqual((s["on"], s["show"], s["limit"], s["days"], s["pause"], s["queue"]), (False, True, None, None, True, []))
        self.assertEqual(list(s["rows"]), list(D.KINDS) + ["mine"])

    def test_start_stop_remove(self):
        self.assertTrue(self.post("start", kind="armor")["ok"])
        self.wait()
        r = self.post("stop", kind="all")
        self.assertEqual((r["ok"], r["models"]["rows"]["armor"]["full"]), (True, True))
        self.assertEqual(self.cfg, {"live_path": "x", "models": False, "downloads": {"kept": ["armor"]}})
        r = self.post("remove", kind="armor")
        self.assertEqual((r["ok"], r["bytes"], r["models"]["used"], self.cfg["downloads"]), (True, 440, 0, {}))

    def test_choices(self):
        self.assertTrue(self.post("set", limit=500, days=30, pause=False)["ok"])
        self.assertEqual(self.cfg["downloads"], {"limit": 500, "days": 30, "pause": False})
        self.assertFalse(self.post("set", limit=501)["ok"])
        self.assertTrue(self.post("on")["models"]["on"])
        self.assertFalse(self.post("3d-off")["models"]["show"])
        self.assertEqual(self.cfg["downloads"]["limit"], 500)

    def test_nonsense(self):
        for what in ("start", "stop", "remove"):
            for kind in ("../x", "", None, 5, ["ships"], {}):
                self.assertEqual(self.post(what, kind=kind), {"ok": False})
        self.assertEqual(sc_stats.models_post("remove", "{"), {"ok": False})
        self.assertEqual(sc_stats.models_post("remove", "[1]"), {"ok": False})

    def test_my_ships_are_the_ones_of_the_ships_page(self):
        flown = {"One": ["AEGS_A", ""], "Two": ["AEGS_B", "aegs_a"], "Test": ["AEGS_C"]}
        acc = lambda sessions, handle, *a: {"csr": {"ships": {"list": [{"n": c, "c": c} for c in flown[handle]]}}}
        with mock.patch.object(sc_stats, "build_account", acc):
            data = {"ch": {"LIVE": sc_stats.build_channel([{"handle": "One"}, {"handle": "Two"}]), "PTU": sc_stats.build_channel([{"handle": "Test"}])}}
        self.assertEqual(sc_stats.my_ships(data), ["aegs_a", "aegs_b"])
        del data["ch"]["LIVE"]
        self.assertEqual(sc_stats.my_ships(data), ["aegs_c"])
        self.assertEqual(sc_stats.my_ships({}), [])


class Shipped(unittest.TestCase):
    """The lists that come with CSR."""

    def test_every_model_has_its_textures_listed(self):
        """Fails after a change of sc_show.json until tools/build_show_uses.py has run."""
        m, u = sc_show._manifest(), D.uses()
        models = {m["blobs"][n][3][:16] for k in ("ship", "gun", "hand", "armor") for n in m["items"][k].values()}
        self.assertEqual(models - set(u["of"]), set())
        self.assertLessEqual(set(u["tex"]), set(m["items"]["tex"]))
        self.assertEqual({m["blobs"][n][3][:16] for n in m["items"]["ship"].values()} - set(u["look"]), set())

    def test_sizes(self):
        lib = D.Library(sc_assets.Store(sc_assets._manifest(), "nowhere"), sc_show.Store(sc_show._manifest(), "nowhere"), "nowhere")
        rows = lib.state()["rows"]
        self.assertTrue(all(rows[k]["of"] > 50 * MB for k in D.KINDS))
        self.assertGreater(rows["ships"]["of"], rows["armor"]["of"])

    def test_in_the_exe(self):
        with open(os.path.join(ROOT, "csr.spec"), encoding="utf-8") as fh:
            spec = fh.read()
        for name in (D.FILE, "sc_downloads", "sc_csr_downloads"):
            self.assertIn(f'"{name}"', spec)

    def test_the_tool_reads_what_the_viewer_loads(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import build_show_uses as B
        J = {"draws": [[0, 0, 3], [1, 0, 3]], "mats": [{"d": "t0", "dirt": "no"}, {"bl": {"m": "t1"}, "ir": {"d": "t2"}, "B": [{"det": "t3"}]}, {"n": "t4"}],
             "paints": [{"tag": "Default"}, {"tag": "Own", "var": {"0": 2}, "pal": {"dt": "t5"}}, {"tag": "Red", "var": {"1": 2}}]}
        head = json.dumps(J).encode()
        blob = gzip.compress(b"SG1\0" + len(head).to_bytes(4, "little") + head + b"\0" * 99999)
        m = {"items": {"ship": {"a": 0, "a_own": 0}, "tex": {f"t{i}": i for i in range(6)}}, "blobs": [["p", 0, 1, "ab" * 32]], "look": {"a_own": "Own"}}
        got = B.build(m, lambda n: blob)
        self.assertEqual(got["of"], {"ab" * 8: [0, 1, 2, 3, 4, 5]})
        self.assertEqual(got["look"], {"ab" * 8: {"Default": [0, 1, 2, 3], "Own": [1, 2, 3, 4, 5]}})


@unittest.skipUnless(NODE, "needs node")
class Page(unittest.TestCase):
    def js(self, code):
        js = sc_csr_downloads.DOWNLOADS_JS
        head = "const fmt=n=>n.toLocaleString('en-US');" + js[:js.index("function dlBuild")]
        r = subprocess.run([NODE, "-e", head + "process.stdout.write(JSON.stringify((()=>{" + code + "})()))"], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def test_sizes(self):
        self.assertEqual(self.js("return [0,3,772e6,999.6e6,2e9,2936e6].map(dlSize)"), ["0 MB", "1 MB", "772 MB", "1 GB", "2 GB", "2.9 GB"])
        self.assertEqual(self.js("return dlMB(1348e6)"), "1,348 MB")

    def test_buttons(self):
        r = "{have:9,of:10,frees:310e6,full:false}"
        self.assertEqual(self.js(f"return dlButtons('ships',{r},{{queue:[]}}).map(b=>b[0])"), ["Download", "Remove"])
        self.assertEqual(self.js(f"return dlButtons('ships',{r},{{queue:['ships']}})[0]"), ["Stop", "stop"])
        self.assertEqual(self.js("return dlButtons('ships',{full:true,frees:0,of:1},{queue:[]})"), [["Complete", ""], ["Remove", "ask", True]])

    def test_progress(self):
        self.assertEqual(self.js("return [null,2,51,60,250,3600,7500].map(dlLeft)"), ["", "5\u00a0s\u00a0Left", "55\u00a0s\u00a0Left", "1\u00a0min\u00a0Left", "4\u00a0min\u00a0Left", "1\u00a0h\u00a0Left", "2\u00a0h\u00a05\u00a0min\u00a0Left"])
        self.assertEqual(self.js("return [null,512e3,12.44e6].map(dlSpeed)"), ["", "512\u00a0KB/s", "12.4\u00a0MB/s"])
        m = "{paused:%s,run:{age:9,kind:'mine',speed:12.4e6,kinds:{mine:{got:187e6,of:821e6,left:51},armor:{got:0,of:9,left:null}}}}"
        self.assertEqual(self.js(f"return ['mine','armor','fps'].map(k=>dlRow(k,{m % 'false'}))"), ["22 %, 12.4\u00a0MB/s, 55\u00a0s\u00a0Left", "Waiting", ""])
        self.assertEqual(self.js("return dlRow('mine',{paused:true,run:{age:9,kind:'mine',speed:null,kinds:{mine:{got:1,of:2,left:null}}}})"), "50 %, Paused")
        u = "{age:%s,broke:%s,kind:'mine',speed:null,kinds:{mine:{got:1,of:2,left:null}}}"
        head = lambda **k: self.js("return dlHead({queue:['mine','fps'],paused:%s,drive:'C:',free:%s,error:%s,run:%s})" % (k.get("paused", "false"), k.get("free", "9e9"), k.get("error", "null"), u % (9, k.get("broke", "false"))))
        self.assertEqual([head(), head(paused="true"), head(broke="true", error="{why:'offline'}"), head(broke="true", error="{why:'space'}"), head(broke="true", error="{why:'space'}", free="0")],
                         ["Downloading Flown Ships, 1 Waiting", "Flown Ships Paused, Game Is Running", "Flown Ships Stopped, No Connection to GitHub", "Flown Ships Stopped, Can\u2019t Save on C:", "Flown Ships Stopped, No Space on C:"])
        self.assertEqual(self.js("const m={queue:['mine'],run:%s};return [!!dlRun(m),dlRow('mine',m)]" % (u % (1, "false"))), [False, ""])       # a second: the page doesn't jump
        self.assertEqual(self.js("return dlRow('mine',{queue:[],run:%s})" % (u % (1, "true"))), "50 %, Stopped")

    def test_messages(self):
        self.assertEqual(self.js("return [{paused:true,error:{why:'offline'}},{error:{why:'limit',need:1386e6},limit:500},{error:{why:'space',need:5e6},drive:'C:'},{error:{why:'space'}},{error:{why:'offline'}},{error:{why:'missing'}},{error:null}].map(m=>dlText(m,''))"),
                         ["", "Size limit is 500 MB, 1.4 GB needed.", "Not enough space on C:, 5 MB needed.", "Not enough space on the drive.", "No connection to GitHub, try again later.", "Some Files Were Not Found. Try Again Later.", ""])

    def test_asks_once_a_second_at_most_and_only_in_view(self):
        self.assertIn("if(DL&&DL.queue.length&&dlOpen()) dlT=setTimeout(dlLoad,1000)", sc_csr_downloads.DOWNLOADS_JS)
        self.assertNotIn("setInterval", sc_csr_downloads.DOWNLOADS_JS)

    def test_the_choices_of_the_page_are_the_ones_csr_takes(self):
        import re
        for i, have in (("dlLimit", D.LIMITS), ("dlDays", D.DAYS)):
            box = re.search(rf'<select id="{i}">(.*?)</select>', sc_stats.HTML_TEMPLATE)[1]
            self.assertEqual(tuple(int(v) if v else None for v in re.findall(r'value="(\d*)"', box)), have)


if __name__ == "__main__":
    unittest.main()
