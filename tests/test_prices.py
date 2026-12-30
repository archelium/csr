"""Shop prices from CSR's GitHub: the check of the file, which one wins, when it is loaded, the page and the tool. GitHub is a local server here."""
import contextlib
import datetime
import gzip
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import pack_prices as T  # noqa: E402
import sc_csr_shops as S  # noqa: E402
import sc_prices as P  # noqa: E402
import sc_stats  # noqa: E402
import sc_update as U  # noqa: E402
from tests import test_csr_loadouts as L  # noqa: E402
from tests.test_update import Base, Host, Server  # noqa: E402

DAY = datetime.date(2030, 2, 1)


def doc(day="2030-01-10", price=100, n=4, **kv):
    return {"from": "Cornerstone", "patch": "5.0.205-LIVE.1", "date": day, "shops": [["Guns", "Rest", "Pyro"], ["<b>Bar", "", "Nyx"]],
            "items": {f"gun_{i}": [[0, price + i, None], [1, price + 50, 3]] for i in range(n)}, **kv}


def raw(d):
    return json.dumps(d, ensure_ascii=False).encode()


def asset(b, day="2030-01-11T00:00:00Z", tag="prices"):
    return {"name": U.PRICES, "state": "uploaded", "size": len(b), "digest": "sha256:" + hashlib.sha256(b).hexdigest(), "updated_at": day,
            "browser_download_url": f"{U.DOWNLOAD_PREFIX}{tag}/{U.PRICES}"}


class Form(unittest.TestCase):
    def bad(self, b):
        with self.assertRaises(ValueError):
            P.parse(b, DAY)

    def test_good(self):
        d = P.parse(raw(doc(more="x")), DAY)
        self.assertEqual(sorted(d), ["date", "from", "items", "patch", "shops"])          # nothing CSR doesn't know
        self.assertEqual(P.parse(raw(doc(items={"a": [[1, 9, None], [0, 5, 1]]})), DAY)["items"]["a"], [[0, 5, 1], [1, 9, None]])      # cheapest first

    def test_the_shipped_file(self):
        with open(os.path.join(ROOT, "sc_shops.json"), "rb") as fh:
            b = fh.read()
        self.assertLess(len(b), P.MAX_BYTES / 2)
        self.assertEqual(P.parse(b), json.loads(b))

    def test_anything_off_is_refused(self):
        for kv in ({"date": "2030-13-01"}, {"date": "30-01-10"}, {"date": 5}, {"date": "2030-02-09"}, {"patch": "<b>"}, {"patch": None}, {"from": ""}, {"from": "x" * 41},
                   {"shops": []}, {"shops": {}}, {"shops": [["a", "b"]]}, {"shops": [["a", "b", 3]]}, {"shops": [["a\n", "b", "c"]]}, {"shops": [["x" * 121, "b", "c"]]},
                   {"items": {}}, {"items": []}, {"items": {"<a>": [[0, 1, None]]}}, {"items": {"__proto__": [[0, 1, None]]}}, {"items": {"a": []}}, {"items": {"a": [[0, 1]]}},
                   {"items": {"a": [[2, 1, None]]}}, {"items": {"a": [[-1, 1, None]]}}, {"items": {"a": [[0, 0, None]]}}, {"items": {"a": [[0, -5, None]]}},
                   {"items": {"a": [[0, 1.5, None]]}}, {"items": {"a": [[0, "1", None]]}}, {"items": {"a": [[0, True, None]]}}, {"items": {"a": [[0, 10 ** 12, None]]}},
                   {"items": {"a": [[0, 1, -1]]}}, {"items": {"a": [[0, 1, "x"]]}}):
            self.bad(raw(doc(**kv)))
        self.bad(b"")
        self.bad(b"[]")
        self.bad(b"\xff\xfe")
        self.bad(raw(doc())[:-9])
        self.bad(b"<html>not found</html>")
        self.bad(b'{"items":{"a":[[0,NaN,null]]}}')
        self.bad(b"[" * 200000)
        self.bad(raw(doc()) + b" " * P.MAX_BYTES)


class Case(Base):
    """A CSR with prices of 2030-01-10 and a GitHub with `self.rel`."""
    def setUp(self):
        super().setUp()
        p = mock.patch.object(P, "date", type("D", (datetime.date,), {"today": classmethod(lambda c: DAY)}))
        p.start()
        self.addCleanup(p.stop)
        self.own = os.path.join(self.dir, "own.json")
        self.ship(doc())
        self.host, self.clock, self.calls, self.rel, self.got = Host(), 1_000_000.0, 0, [], []
        fetch = U.fetch_small

        def releases():
            self.calls += 1
            if self.rel is None:
                raise OSError("no internet")
            return U.slim_releases(self.rel)
        for k, v in (("fetch_releases", releases), ("fetch_small", lambda a: (self.got.append(a["url"]), fetch(a))[1])):
            p = mock.patch.object(U, k, v)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(os.environ)
        p.start()
        self.addCleanup(p.stop)
        os.environ.pop("CSR_NO_UPDATE_CHECK", None)
        self.csr()

    def ship(self, d):
        with open(self.own, "wb") as fh:
            fh.write(raw(d))

    def csr(self):
        """CSR starts."""
        self.store = P.Prices(self.own)
        self.store.setup(self.dir)
        self.u = U.Updater(self.host, "2.0.0-beta.48", self.dir, None, now=lambda: self.clock)

    def upload(self, d, **kv):
        Server.blob = d if isinstance(d, bytes) else raw(d)
        self.rel = [{"tag_name": "prices", "prerelease": True, "draft": False, "assets": [asset(Server.blob, **kv)]}]

    def tick(self, later=0):
        self.clock += later
        self.u.check()
        return self.u.prices(self.store)

    def day(self):
        return self.store.state()["date"]


class Load(Case):
    def test_newer_prices_arrive_once(self):
        self.upload(doc("2030-01-20", 200))
        self.assertEqual(self.tick(), "new")
        self.assertEqual((self.day(), self.store.current()[0]["items"]["gun_0"][0]), ("2030-01-20", [0, 200, None]))
        self.assertEqual([self.tick(3700) for _ in range(3)], ["same"] * 3)
        self.csr()                                              # also after a restart
        self.assertEqual((self.tick(3700), self.day()), ("same", "2030-01-20"))
        self.assertEqual(len(self.got), 1)
        self.assertEqual(self.calls, 5)                         # one question an hour as before, none for the prices
        self.assertEqual([f for f in os.listdir(self.dir) if f.endswith(".tmp")], [])

    def test_no_release_with_prices(self):
        self.assertEqual((self.tick(), self.u.prices(self.store, force=True), self.day()), ("same", "same", "2030-01-10"))

    def test_the_release_is_no_version(self):
        self.upload(doc("2030-01-20"))
        self.tick()
        self.assertIsNone(self.u.target())
        self.assertIsNone(self.u.state()["beta"])

    def test_the_last_upload_counts_in_any_release(self):
        a, b = asset(b"a", "2030-01-12T00:00:00Z"), asset(b"b", "2030-01-15T00:00:00Z", "v2.0.0")
        rel = U.slim_releases([{"tag_name": "prices", "assets": [a]}, {"tag_name": "v2.0.0", "assets": [b]}, {"tag_name": "v3", "assets": []}])
        self.assertEqual(U.prices_asset(rel)["day"], "2030-01-15T00:00:00Z")
        for k, v in (("digest", None), ("size", P.MAX_BYTES + 1), ("size", "5"), ("state", "new"), ("browser_download_url", "https://evil.example/" + U.PRICES)):
            self.assertIsNone(U.prices_asset(U.slim_releases([{"tag_name": "prices", "assets": [dict(a, **{k: v})]}])), k)

    def test_an_old_list_is_asked_for_again(self):
        with open(os.path.join(self.dir, "sc_updates.json"), "w") as fh:
            json.dump({"t": self.clock, "releases": [{"tag": "v1.0.0", "asset": None}]}, fh)     # written by a CSR that knew no prices
        self.upload(doc("2030-01-20"))
        self.csr()
        self.assertEqual(self.tick(), "new")

    def test_after_an_update_of_csr(self):
        self.upload(doc("2030-01-20", 200))
        self.tick()
        self.ship(doc("2030-01-25", 300))                       # the new version brings later ones
        self.csr()
        self.assertEqual((self.day(), self.tick(3700), len(self.got)), ("2030-01-25", "same", 1))
        self.ship(doc("2030-01-10"))                            # the update was undone: the download counts again
        self.csr()
        self.assertEqual(self.day(), "2030-01-20")
        self.upload(doc("2030-01-28", 400))
        self.assertEqual((self.tick(3700), self.day()), ("new", "2030-01-28"))

    def test_older_or_same_day_is_left_alone(self):
        for day in ("2030-01-05", "2030-01-10"):
            self.upload(doc(day, 999))
            self.assertEqual((self.tick(3700), self.tick(3700), self.day()), ("same", "same", "2030-01-10"))
        self.assertEqual(len(self.got), 2)                      # each was loaded once
        self.csr()
        self.assertEqual((self.tick(3700), len(self.got)), ("same", 2))

    def test_uploaded_before_csrs_own_were_read(self):
        self.upload(doc("2030-01-20"), day="2030-01-08T00:00:00Z")
        self.assertEqual((self.tick(), self.got), ("same", []))

    def test_what_csr_has_isnt_loaded(self):
        self.upload(doc())
        self.assertEqual((self.tick(), self.got), ("same", []))


class Trouble(Case):
    def test_a_broken_file(self):
        self.upload(doc("2030-01-20", 200))
        self.tick()
        for i, bad in enumerate((b"<html>", raw(doc("2030-01-21", shops=[["a", "b", 3]])), raw(doc("2030-01-22", n=1)))):       # the last one lost most items
            self.upload(bad)
            self.assertEqual((self.tick(3700), self.day()), ("failed", "2030-01-20"))
            self.assertEqual(self.tick(7300), "same")           # not every hour again
            self.assertEqual(len(self.got), 2 + 2 * i)
            self.assertEqual(self.u.prices(self.store, force=True), "failed")      # the click tries again and says so
        self.csr()
        self.assertEqual(self.day(), "2030-01-20")

    def test_not_what_was_announced(self):
        self.upload(doc("2030-01-20"))
        good, Server.blob = Server.blob, Server.blob.replace(b"100", b"101")
        self.assertEqual((self.tick(), self.day()), ("failed", "2030-01-10"))
        Server.blob = good[:-20]
        self.assertEqual(self.tick(400), "failed")
        Server.blob = good                                      # the connection was bad, not the file
        self.assertEqual(self.tick(700), "new")

    def test_the_waits(self):
        self.upload(doc("2030-01-20"))
        Server.redirect = "https://evil.example/x"
        self.assertEqual(self.tick(), "failed")
        self.assertEqual([self.tick(200), self.tick(150)], ["same", "failed"])     # 5 minutes, then 10
        self.assertEqual([self.tick(500), self.tick(150)], ["same", "failed"])
        self.assertEqual(self.calls, 1)
        Server.redirect = None
        self.assertEqual((self.tick(1300), self.day()), ("new", "2030-01-20"))

    def test_no_internet(self):
        self.rel = None
        self.assertEqual((self.tick(), self.day()), ("same", "2030-01-10"))
        self.assertEqual(self.u.prices(self.store, force=True), "failed")

    def test_off_and_test_copies(self):
        self.upload(doc("2030-01-20"))
        self.u.set_settings({"mode": "off"})
        self.assertEqual((self.tick(), self.calls), ("same", 0))
        self.assertEqual(self.u.prices(self.store, force=True), "new")             # Update Now is a click
        self.u.set_settings({"mode": "ask"})
        os.environ["CSR_NO_UPDATE_CHECK"] = "1"
        self.upload(doc("2030-01-22"))
        self.assertEqual((self.tick(3700), self.calls, self.day()), ("same", 1, "2030-01-20"))

    def test_a_click_right_after_a_check_asks_once(self):
        self.upload(doc("2030-01-20"))
        self.u.check()
        self.assertEqual((self.u.prices(self.store, force=True), self.calls), ("new", 1))

    def test_a_damaged_download_on_the_disk(self):
        self.upload(doc("2030-01-20"))
        self.tick()
        with open(self.store.path, "r+b") as fh:
            fh.truncate(80)
        self.csr()
        self.assertEqual(self.day(), "2030-01-10")
        self.assertEqual((self.tick(3700), self.day()), ("new", "2030-01-20"))

    def test_the_disk_is_full(self):
        self.upload(doc("2030-01-20"))
        with mock.patch.object(P.os, "replace", side_effect=OSError("full")):
            self.assertEqual((self.tick(), self.day()), ("failed", "2030-01-10"))


class Page(Case):
    def test_the_answer_changes_with_the_prices(self):
        with mock.patch.object(S, "PRICES", self.store), mock.patch.object(S, "_GZ", {}):
            code, b, _, head = S.answer()
            self.assertEqual(json.loads(gzip.decompress(b))["date"], "2030-01-10")
            self.assertEqual(S.answer(head["ETag"])[0], 304)
            self.upload(doc("2030-01-20", 200))
            self.tick()
            code, b, _, _ = S.answer(head["ETag"])
            d = json.loads(gzip.decompress(b))
            self.assertEqual((code, d["date"], d["rev"]), (200, "2030-01-20", self.store.state()["rev"]))

    def test_update_now(self):
        self.upload(doc("2030-01-20", 200))
        with mock.patch.object(S, "PRICES", self.store), mock.patch.dict(sc_stats._UPDATER, u=self.u), mock.patch.multiple(
                sc_stats, reload_catalogues=lambda: None, stamp_online=lambda k: None, _profile_cache_path=lambda: os.path.join(self.dir, "none"), cstep=lambda *a: None):
            self.assertEqual(sc_stats.refresh_online_data(), "new")
            self.rel, self.clock = None, self.clock + 100
            self.assertEqual(sc_stats.refresh_online_data(), "failed")

    def test_only_the_prices_failed(self):
        with mock.patch.object(S, "PRICES", self.store), mock.patch.dict(sc_stats._UPDATER, u=self.u):
            self.upload(doc("2030-01-20", 200))
            good, self.rel = self.rel, None
            self.assertEqual(self.tick(), "same")
            self.assertNotIn("failed", sc_stats.prices_state())                    # by itself it stays silent
            self.assertEqual(self.u.prices(self.store, force=True), "failed")
            self.assertEqual((sc_stats.prices_state()["failed"], sc_stats.prices_state()["date"]), ("offline", "2030-01-10"))
            self.rel, Server.blob = good, b"<html>"
            self.assertEqual(self.u.prices(self.store, force=True), "failed")
            self.assertEqual(sc_stats.prices_state()["failed"], "damaged")
            self.upload(doc("2030-01-20", 200))
            self.assertEqual(self.tick(3700), "new")                               # solved by the hourly check
            self.assertNotIn("failed", sc_stats.prices_state())

    def test_the_note_goes_when_there_is_nothing_newer(self):
        self.rel = None
        self.u.prices(self.store, force=True)
        for _ in range(4):                                      # still no internet: the old list doesn't take the note away
            self.tick(30)
            self.assertEqual(self.u.p_error, "offline")
        self.rel = []
        self.tick(3700)
        self.assertIsNone(self.u.p_error)

    @unittest.skipUnless(L.NODE, "needs node")
    def test_the_window_finishes(self):
        """R9: only a failure of the whole update looks like one"""
        t = sc_stats.HTML_TEMPLATE
        code = t[t.index("$('#olBtn').onclick="):t.index("// ---- settings window ----")]
        def run(answer):
            js = ("const E={}, $=k=>E[k]=E[k]||{}, out=[], modal=()=>{}, location={reload:()=>out.push('reload')}, sessionStorage={setItem:(k,v)=>out.push(k+' '+v)};"
                  "const CSRTerm={start(){},finish:f=>{ out.push('finish'); f(); },fail:m=>out.push('fail '+m)}, fetch=async()=>({json:async()=>(" + answer + ")});\n"
                  + code + "\n$('#olBtn').onclick(); setTimeout(()=>process.stdout.write(JSON.stringify(out)),20);")
            r = subprocess.run([L.NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr[-600:])
            return json.loads(r.stdout)
        self.assertEqual(run("{ok:true,prices:'failed'}"), ["finish", "csr_open online", "reload"])
        self.assertEqual(run("{ok:true,prices:'new'}"), ["finish", "reload"])
        self.assertEqual(run("{ok:false}"), ["fail The update failed."])

    @unittest.skipUnless(L.NODE, "needs node")
    def test_date_and_patch(self):
        js = "globalThis.dayShort=s=>s; globalThis.dayLong=s=>s; globalThis.bpHas=()=>0; WG.who=currentChannel+'|'+currentAccount; WG.loot=new Set(); WG.d=" + json.dumps(dict(doc(), loot=[], gives={}, rev="a")) + ";"
        got = L.page(js + "const f=b=>{ globalThis.A=()=>({career:{build:b}}); return wgHtml('gun_0',[],'').match(/Prices From [^<]*/)[0]; }; return [f('5.0.205.51942'),f('5.1.210.60000'),f('4.10.1.2'),f(null)];")
        self.assertEqual(got, ["Prices From Cornerstone, 2030-01-10", "Prices From Cornerstone, 2030-01-10, Patch\u00a05.0", "Prices From Cornerstone, 2030-01-10, Patch\u00a05.0", "Prices From Cornerstone, 2030-01-10"])

    @unittest.skipUnless(L.NODE, "needs node")
    def test_names_are_escaped(self):
        d = dict(doc(**{"from": "<i>x"}), loot=[], gives={}, rev="a")
        h = L.page("globalThis.A=()=>({career:{}}); globalThis.dayShort=s=>s; globalThis.dayLong=s=>s; globalThis.bpHas=()=>0; WG.loot=new Set(); WG.d=" + json.dumps(d) + "; return wgHtml('gun_0',[],'');")
        self.assertIn("&lt;b&gt;Bar", h)
        self.assertIn("&lt;i&gt;x", h)
        self.assertNotRegex(h, r"<b>Bar|<i>x")


class Tool(unittest.TestCase):
    def run_tool(self, old, new, *more):
        with tempfile.TemporaryDirectory() as t:
            f = {n: os.path.join(t, n) for n in ("old", "new", "out")}
            for n, d in (("old", old), ("new", new)):
                with open(f[n], "wb") as fh:
                    fh.write(raw(d))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = T.main(["--old", f["old"], "--new", f["new"], "--out", f["out"], *more])
            got = None
            if os.path.isfile(f["out"]):
                with open(f["out"], "rb") as fh:
                    got = fh.read()
            return code, out.getvalue(), got

    def test_counts(self):
        old, new = doc("2020-01-10", n=60), doc("2020-01-20", n=60)
        new["items"]["gun_1"][0][1] = 105                       # was 101
        new["items"]["gun_2"][0][1] = 9000
        del new["items"]["gun_3"]
        new["shops"].reverse()                                  # the numbers of the shops don't matter
        for rows in new["items"].values():
            for r in rows:
                r[0] = 1 - r[0]
        code, text, got = self.run_tool(old, new)
        self.assertEqual((code, got), (0, raw(new)))
        self.assertIn("2 changed, 0 new, 2 gone, 1 items without any price now, 1 look wrong", text)
        self.assertIn("gun_2  Guns, Rest, Pyro  9,000  was 102", text)
        self.assertIn("gh release upload prices", text)

    def test_stops(self):
        old = doc("2020-01-10", n=20)
        for new, say in ((doc("2020-01-10", 101, n=20), "not later"), (doc("2020-01-20", n=9), "CSR would refuse"), (doc("2020-01-20", 900, n=20), "look wrong")):
            code, text, got = self.run_tool(old, new)
            self.assertEqual((code, got), (2, None))
            self.assertIn(say, text)
        self.assertEqual(self.run_tool(old, doc("2020-01-20", 900, n=20), "--force")[0], 0)
        code, text, got = self.run_tool(old, doc("2020-01-20", patch="<b>"), "--force")
        self.assertEqual((code, got), (1, None))                # never one CSR would refuse


if __name__ == "__main__":
    unittest.main()
