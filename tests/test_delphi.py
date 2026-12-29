"""Ranks read off mobiGlas: real pages cut to the cards (no name, no balance), the reader's looks, and what is saved."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zlib
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_pages  # noqa: E402
import sc_csr_ranks  # noqa: E402
import sc_csr_steel  # noqa: E402
import sc_delphi as d  # noqa: E402
import sc_plan  # noqa: E402
import sc_stats  # noqa: E402
from tests.test_csr_bp import NODE  # noqa: E402
from tests.test_csr_pages import catalogs, ses  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures", "delphi")
with open(os.path.join(ROOT, "sc_missions.json"), encoding="utf-8") as fh:
    LADDERS = {n: f["l"] for n, f in json.load(fh)["factions"].items() if f.get("l")}
with open(os.path.join(FIX, "pages.json"), encoding="utf-8") as fh:
    PAGES = json.load(fh)


def pixels(name):
    w, h = PAGES[name]["size"]
    with open(os.path.join(FIX, name + ".rgb.z"), "rb") as fh:
        rgb = zlib.decompress(fh.read())
    px = bytearray(4 * w * h)
    px[0::4], px[1::4], px[2::4] = rgb[2::3], rgb[1::3], rgb[0::3]
    return px, w, h


def text(name):
    return [(t, r) for t, r in PAGES[name]["text"]]


class Pages(unittest.TestCase):
    def check(self, name, faction, rank, part, rep):
        got = d.read(text(name), *pixels(name), LADDERS)
        self.assertEqual([(r.get("faction"), r.get("rank")) for r in got], [(faction, rank)])
        self.assertAlmostEqual(got[0]["part"], part, delta=.015)
        self.assertAlmostEqual(got[0]["rep"], rep, delta=.015 * max(got[0]["span"], 1))

    def test_real_pages(self):
        self.check("red_wind_hauling", "Red Wind Linehaul", "Senior", .98, 16425)
        self.check("covalex_top", "Covalex", "Master", 1, 16600)
        self.check("northrock_bounty", "Northrock Service Group (Bounty Hunting)", "Associate Tracker", .167, 9167)
        self.check("foxwell_security", "Foxwell Enforcement (Security)", "Jr. Security Contractor", .359, 13981)

    def test_darker_and_brighter(self):
        for k in (.8, 1.15):
            px, w, h = pixels("foxwell_security")
            px = px.translate(bytes(min(255, int(v * k)) for v in range(256)))
            self.assertEqual(d.read(text("foxwell_security"), px, w, h, LADDERS)[0]["rank"], "Jr. Security Contractor")

    def test_other_pictures(self):
        self.assertEqual(d.read([], bytearray(400), 10, 10, LADDERS), [])
        px, w, h = pixels("covalex_top")
        self.assertEqual(d.read([(t, r) for t, r in text("covalex_top") if "dossier" not in t.lower()], px, w, h, LADDERS), [])

    def test_no_bars_is_not_read(self):
        px, w, h = pixels("northrock_bounty")
        got = d.read(text("northrock_bounty"), bytearray(len(px)), w, h, LADDERS)
        self.assertEqual([(r["why"], "rep" in r) for r in got], [("part", False)])

    def test_faction_without_a_ladder(self):
        px, w, h = pixels("covalex_top")
        got = d.read(text("covalex_top"), px, w, h, {n: v for n, v in LADDERS.items() if not n.startswith("Covalex")})
        self.assertEqual([r["why"] for r in got], ["unknown"])

    def test_nothing_private_in_the_fixtures(self):
        """The row with the name and the balance is cut away, so is the bottom bar."""
        for n, p in PAGES.items():
            words = " ".join(t for t, _ in p["text"]).lower()
            self.assertNotRegex(words, r"auec|balance|wallet|vehicles|@", n)

    def test_cards_not_up_yet(self):
        px, w, h = pixels("covalex_top")
        self.assertEqual(d.read([x for x in text("covalex_top") if x[1][1] < 300], px, w, h, {}), [])

    def test_ladders_mobiglas_shows(self):
        self.assertEqual(LADDERS["Civilian Defense Force"][1][0], "Applicant")
        self.assertIn("Foxwell Enforcement (Security)", LADDERS)


class Standing(unittest.TestCase):
    STEPS = [["Not Eligible", -100], ["A", 0], ["B", 100], ["C", 300]]

    def test_what_fits(self):
        s = lambda f, l: d.standing(dict(enumerate(f)), set(l), self.STEPS)
        self.assertEqual(s([0, 1, .4, 0], [2]), (2, .4))
        self.assertEqual(s([0, 1, .4, 0], [2, 3]), (2, .4))         # the next card sees the line too
        self.assertEqual(s([0, 1, 1, 1], []), (3, 1.0))
        for f, l in (([0, 1, .4, 0], []), ([0, .2, .4, 0], [2]), ([0, 1, .4, 1], [2]), ([0, 1, .4, 0], [1, 3]), ([0, 1, None, 0], [2])):
            self.assertIsNone(s(f, l), (f, l))

    def test_rep(self):
        self.assertEqual([d.rep_of(self.STEPS, *q) for q in ((1, .5), (2, .25), (3, 1))], [50, 150, 300])


class Looks(unittest.TestCase):
    def setUp(self):
        self.r = d.Reader(LADDERS, ocr=mock.Mock, window=lambda: None, shot=None)

    row = staticmethod(lambda part=.5, track="Hauling", **k: dict({"title": "Acme", "track": track, "faction": "Acme", "rank": "B", "part": part, "rep": 150, "span": 200}, **k))
    bad = staticmethod(lambda track="Hauling", **k: dict({"title": "Acme", "track": track, "why": "unknown"}, **k))

    def rows(self):
        return self.r.answer()["rows"]

    def test_two_alike(self):
        self.r.take([self.row(.5)])
        self.assertEqual(self.rows(), [])
        self.r.take([self.row(.7)])
        self.assertEqual(self.rows(), [])
        self.r.take([self.row(.7)])
        self.assertEqual([q["part"] for q in self.rows()], [.7])

    def test_unread_after_four_and_replaced(self):
        for i in range(3):
            self.r.take([self.bad("")])
        self.assertEqual(self.rows(), [])
        self.r.take([self.bad("")])
        self.assertEqual([q["why"] for q in self.rows()], ["unknown"])
        for i in range(2):
            self.r.take([self.row()])
        self.assertEqual([q["rep"] for q in self.rows()], [150])
        for i in range(9):
            self.r.take([self.bad()])
        self.assertEqual([q["rep"] for q in self.rows()], [150])

    def test_heading_missed_once_is_the_same_faction(self):
        for t in ("Hauling", "Hauling", "", ""):
            self.r.take([self.row(track=t)])
        self.assertEqual([q["track"] for q in self.rows()], ["Hauling"])


class Running(unittest.TestCase):
    """The loop with a made-up window, screen and clock."""

    def run_it(self, windows, eye=None, lease=None):
        t, seen, name = [0.0], [], "foxwell_security"
        px, w, h = pixels(name)
        made = []

        class Eye:
            ready, closed = eye is None, False

            def __init__(self):
                made.append(self)

            def read(self, *a):
                return text(name) if win[0] == "page" else []

            def close(self):
                self.closed = True
        win, left = [None], list(windows)

        def window():
            win[0] = left.pop(0) if left else None
            return None if win[0] is None else (0, 0, w, h)

        def sleep(s):
            t[0] += s
            seen.append(r.state)
            if not left and lease is None:
                r.stop()
        r = d.Reader(LADDERS, ocr=Eye, window=window, shot=lambda *a: px, sleep=sleep, now=lambda: t[0])
        with mock.patch.object(d.threading, "Thread"):
            r.start()
        r.run(r.run_no)
        return r, seen, made

    def test_states_and_rows(self):
        r, seen, made = self.run_it([None, "x", "page", "page"])
        self.assertEqual(seen, ["away", "other", "page", "page"])
        self.assertEqual([q["rank"] for q in r.answer()["rows"]], ["Jr. Security Contractor"])
        self.assertTrue(all(e.closed for e in made))
        with mock.patch.object(d.threading, "Thread"):
            r.start(keep=True)
            self.assertEqual(len(r.answer()["rows"]), 1)
            r.start()
            self.assertEqual(r.answer()["rows"], [])

    def test_ends_without_a_page(self):
        r, seen, made = self.run_it([], lease=True)
        self.assertEqual((r.on, r.state), (False, "late"))
        self.assertLessEqual(len(seen) * d.LOOK_S, d.LEASE_S + 1)
        self.assertTrue(made[0].closed)

    def test_no_recognition(self):
        self.assertEqual(self.run_it([None], eye=False)[0].state, "none")

    def test_never_writes(self):
        with open(d.__file__, encoding="utf-8") as fh:
            self.assertNotRegex(fh.read(), r"\bopen\(|urlopen|SendInput|keybd_event")


class Saving(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        runs = [ses("5.0", 5, contracts_cls={"acme_easy": 5})]
        for p in (mock.patch.object(sc_stats, "_APP_DIR", self.dir.name), catalogs(), mock.patch.dict(sc_stats._PLAN_NOW, clear=True),
                  mock.patch.object(sc_stats, "load_archive", lambda *a, **k: runs), mock.patch.object(sc_stats, "_RANKS", None)):
            p.start()
            self.addCleanup(p.stop)

    def save(self, *ranks, **kw):
        return sc_stats.ranks_do(dict({"do": "save", "channel": "LIVE", "account": "Pilot", "ranks": list(ranks)}, **kw))

    def own(self):
        return sc_plan.own_rep(sc_stats.load_config(), "Pilot")

    def test_goes_where_typed_rep_goes(self):
        sc_stats.update_config(other=1)
        with mock.patch.object(sc_stats, "update_config", side_effect=sc_stats.update_config) as w:
            got = self.save(["Acme", 1650])
        self.assertEqual((got["ok"], w.call_count), (True, 1))
        self.assertEqual(got["plan"]["rep"]["Acme"]["have"], 1650)
        self.assertEqual((self.own()["Acme"]["rep"], self.own()["Acme"]["counted"]), (1650, 300))
        self.assertEqual(sc_stats.load_config()["other"], 1)

    def test_a_lower_rank_that_was_ticked_holds(self):
        self.assertEqual(self.save(["Acme", 200])["plan"]["rep"]["Acme"]["have"], 200)
        self.assertEqual(sc_stats.save_own_rep({"channel": "LIVE", "account": "Pilot", "faction": "Acme", "rep": 200})["plan"]["rep"]["Acme"]["have"], 300)     # typed, the count wins

    def test_what_comes_after_the_reading(self):
        own = {"Acme": {"rep": 400, "counted": 600, "at": "2026-05-10T12:00:00", "read": True}}
        self.assertEqual(sc_plan.rep_have("Acme", sc_plan.KnownRep({"Acme": 660}), own), (460, "entry"))
        rank = lambda at: sc_plan.KnownRep({"Acme": 600}, {"Acme": {"rep": 500, "at": at}})
        self.assertEqual(sc_plan.rep_have("Acme", rank("2026-05-09T12:00:00"), own)[0], 400)

    def test_refused_and_nothing_saved(self):
        for ranks in ([], [["Acme", 5], ["Nobody", 5]], [["Acme", None]], [["Acme", -4]], [["Acme"]], ["Acme"], [["Acme", 10 ** 9]]):
            self.assertFalse(self.save(*ranks)["ok"], ranks)
        self.assertFalse(self.save(["Acme", 5], account="Nobody")["ok"])
        self.assertFalse(sc_stats.ranks_do([1])["ok"])
        self.assertEqual(self.own(), {})

    def test_start_and_stop_save_nothing(self):
        with mock.patch.object(d.threading, "Thread"):
            self.assertTrue(sc_stats.ranks_do({"do": "start"})["on"])
        self.assertFalse(sc_stats.ranks_do({"do": "stop"})["on"])
        self.assertEqual(self.own(), {})
        self.assertEqual(sc_stats.ranks_state()["rows"], [])


@unittest.skipUnless(NODE, "node not installed")
class Window(unittest.TestCase):
    ROWS = [{"title": "Acme", "track": "Standing", "faction": "Acme", "rank": "Junior", "part": .5, "rep": 1250, "span": 1500},
            {"title": "Bolt", "track": "Hauling", "faction": "Bolt", "rank": "Junior", "part": .1, "rep": 650, "span": 1500},
            {"title": "Cord", "track": "Barter Trade", "faction": "Cord", "rank": "Senior", "part": 1, "rep": 2000, "span": 0},
            {"title": "Dune", "track": "Standing", "faction": "Dune", "rank": "Junior", "part": .5, "rep": 1250, "span": 1500},
            {"title": "Elm", "track": "Security", "why": "unknown"}, {"title": "Fir", "track": "Standing", "faction": "Fir", "why": "part"}]

    def js(self, body):
        L = [["Neutral", 0], ["Junior", 500], ["Senior", 2000]]
        rep = {f: {"have": n, "done": 1 if n else 0, "runs": [], "from": [], "now": "", "next": None} for f, n in (("Acme", 300), ("Bolt", 1900), ("Cord", 0), ("Dune", 1270), ("Fir", 100), ("Gum", 0))}
        steel, pages = sc_csr_steel.STEEL_JS, sc_csr_pages.PAGES_JS
        part = lambda s, a, b: s[s.index(a):s.index(b, s.index(a))]
        code = """
const POST=[],EL={},currentChannel='LIVE',currentAccount='Pilot',PIC_OFF=false,OWN_CHK='x',PLAN={rep:%s},DATA={missions:{factions:%s}},ACC={csr:{plan:PLAN}},A=()=>ACC,planOf=()=>ACC.csr.plan;
const ROWS=%s; let drawn=0, state='page', fail=null, box=null; const redraw=()=>{drawn++;}, modal=(id,on)=>{ box.on=on; }, setInterval=()=>1, clearInterval=()=>{}, addEventListener=()=>{};
const esc=s=>String(s).replace(/&/g,'&amp;'), attrEsc=esc, fmt=n=>n.toLocaleString('en-US'), plural=(n,w)=>fmt(n)+' '+w+(n===1?'':'s'), coinOf=f=>'<svg></svg>', FAC_SHORT={}, CSS={escape:s=>s};
const document={activeElement:null,addEventListener(){},body:{append(m){ box=m; }},createElement:()=>({on:false,innerHTML:'',addEventListener(){},contains:()=>false,querySelector:q=>({focus(){},scrollTop:0})})};
const $=q=>q==='#rkModal'?box:null;
const fetch=async(u,o)=>{ const b=o&&o.body?JSON.parse(o.body):null; if(b) POST.push(b); return {json:async()=>b&&b.do==='save'?(fail?{ok:false,error:fail}:{ok:true,plan:{rep:{}}}):{ok:true,on:true,state,last:'Acme',rows:ROWS}}; };
""" % (json.dumps(rep), json.dumps({f: {"l": L} for f in rep}), json.dumps(self.ROWS)) + part(steel, "const facBase=", "\n") + "\n" + part(steel, "const facName=", "\n") + "\n" + part(pages, "const repOf=", "// the way from") + sc_csr_ranks.RANKS_JS + """
const text=()=>box.innerHTML.replace(/<[^>]+>/g,' ').replace(/\\s+/g,' ').trim(), click=async d=>{ await rkClick({target:{closest:q=>q==='[data-rkrow]'?(d.row?{dataset:{rkrow:d.row}}:null):(d.rk?{dataset:{rk:d.rk}}:null)}}); };
const ticks=()=>[...box.innerHTML.matchAll(/aria-checked="(\\w+)" data-rkrow="([^"]*)"/g)].map(m=>[m[2],m[1]==='true']);
(async()=>{ const out=await (async()=>{""" + body + "})(); console.log(JSON.stringify(out)); process.exit(0); })();"
        r = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        return json.loads(r.stdout)

    def test_while_reading(self):
        a, b, c = self.js("await rkOpen(); const a=text(); state='away'; await rkPoll(); const b=text(); await click({rk:'close'}); return [a,b,[box.on,POST]]")
        self.assertIn("The game has to be in front while CSR reads.", a)
        self.assertIn("4 Read 2 Not Read", a)
        self.assertRegex(a, r"Dune Junior Fir Cancel")             # counted, its page not read yet. Gum has no rep and isn't there
        self.assertIn("Game Not in Front", b)
        self.assertEqual(c, [False, [{"do": "start", "keep": False}, {"do": "stop"}]])

    def test_lower_is_marked_and_not_ticked(self):
        t, ticks, post = self.js("await rkOpen(); await click({rk:'check'}); const t=text(), k=ticks(); await click({rk:'save'}); return [t,k,POST.at(-1)]")
        self.assertEqual(ticks, [["Acme", True], ["Bolt", False], ["Cord", True], ["Dune", True]])
        self.assertIn("1 Below CSR's Count", t)
        self.assertIn("Cord Barter & Trade Senior Top 2,000", t.replace("&amp;", "&"))
        self.assertIn("Elm, Security Not in CSR's List Fir, Standing Not Read", t)
        self.assertEqual(post, {"do": "save", "channel": "LIVE", "account": "Pilot", "ranks": [["Acme", 1250], ["Cord", 2000], ["Dune", 1270]]})      # Dune: the bar is good to 2 %

    def test_your_ticks_stay_when_reading_more(self):
        k, post, end = self.js("await rkOpen(); await click({rk:'check'}); await click({row:'Bolt'}); await click({row:'Acme'}); await click({rk:'more'}); await click({rk:'check'}); const k=ticks(); await click({rk:'save'}); return [k,POST.at(-1).ranks,[box.on,drawn]]")
        self.assertEqual(k, [["Acme", False], ["Bolt", True], ["Cord", True], ["Dune", True]])
        self.assertEqual([r[0] for r in post], ["Bolt", "Cord", "Dune"])
        self.assertEqual(end, [False, 1])

    def test_a_failed_save_keeps_the_list(self):
        t, on = self.js("await rkOpen(); await click({rk:'check'}); fail='Not saved.'; await rkClick({target:{closest:q=>q==='[data-rk]'?{dataset:{rk:'save'}}:null}}); return [text(),[box.on,drawn]]")
        self.assertIn("Not saved.", t)
        self.assertEqual(on, [True, 0])

    def test_nothing_saved_before_the_list(self):
        self.assertEqual([p["do"] for p in self.js("await rkOpen(); await rkPoll(); await click({rk:'check'}); await click({rk:'close'}); return POST")], ["start", "stop"])


if __name__ == "__main__":
    unittest.main()
