"""Ranks read off mobiGlas: real pages cut to the cards (no name, no balance), the reader's looks, and what is saved."""
import json
import math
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
import sc_screen  # noqa: E402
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


    def scroll(self, y0, y1, white=(230, 240, 250), blue=(150, 110, 60)):
        """a page of 1200 x 700 with a bar at its right edge, white from y0 to y1, blue for the rest"""
        w, h, u = 1200, 700, 47
        px = bytearray((40, 36, 32, 0) * (w * h))
        for y in range(218, 540):
            c = white if y0 <= y < y1 else blue
            for x in range(1096, 1101):
                px[4 * (y * w + x):4 * (y * w + x) + 3] = bytes(c)
        return px, w, h, [("DOSSIER", (519, 64, u, 9))]

    def test_scroll_down(self):
        self.assertTrue(d.below(*self.scroll(218, 375)))
        self.assertFalse(d.below(*self.scroll(380, 540)))                       # at its end
        self.assertFalse(d.below(*self.scroll(218, 540)))
        self.assertIsNone(d.below(*self.scroll(0, 0, blue=(70, 66, 62))))       # the thin gray line of a page with one section

    def test_a_gray_line_is_no_scroll_bar_in_any_light(self):
        """2026-12-30: seven pages asked for "Scroll Down". The line is about 45 brighter than its card, light from above made it 70 there"""
        for up in range(45, 200, 15):
            for low in range(20, 200, 15):
                white, blue = tuple(c + up for c in (40, 36, 32)), tuple(c + low for c in (40, 36, 32))
                self.assertIsNone(d.below(*self.scroll(218, 375, white, blue)), (up, low))

    def test_bars_in_any_light(self):
        """brighter light turns a full bar white, less of it hides an empty one. Light from above changes over the page"""
        for a, b, haze in ((1.35, 1, 0), (1.5, 1, 0), (1.5, 1.2, 0), (2, 2, 0), (1, 1, 60), (1, 1, 110), (.5, .5, 0)):
            for n, rank in (("covalex_top", "Master"), ("foxwell_security", "Jr. Security Contractor"), ("red_wind_hauling", "Senior")):
                px, w, h = pixels(n)
                for y in range(h):
                    k = a + (b - a) * y / h
                    px[4 * w * y:4 * w * (y + 1)] = px[4 * w * y:4 * w * (y + 1)].translate(bytes(min(255, int(v * k + haze)) for v in range(256)))
                self.assertEqual([q.get("rank") for q in d.read(text(n), px, w, h, LADDERS)], [rank], (n, a, b, haze))

    def drawn(self, faction, at, part, tilt=0.0, info=False):
        """A page in the colours of the game in a dark cockpit, where a full bar is nearly white: (what the recognition says, picture)"""
        w, h, card = 1600, 900, (67, 52, 15)
        px, steps, text = bytearray((*card, 0) * (w * h)), LADDERS[faction], [("DOSSIER", (690, 92, 62, 12)), (d.base(faction).upper(), (590, 160, 300, 23)), ("STANDING", (603, 262, 95, 13))]

        def box(x0, x1, y0, y1, c):
            for y in range(y0, y1):
                px[4 * (y * w + x0):4 * (y * w + x1)] = bytes((*c, 0)) * (x1 - x0)
        for i, (name, _) in enumerate(steps):
            x, y = 611 + 203 * (i % 4), 415 + 207 * (i // 4)
            box(x - 2, x + 107, y - 18, y - 15, (110, 80, 30))
            box(x - 2, x - 2 + round(109 * (1 if i < at else part if i == at else 0)), y - 18, y - 15, (236, 255, 214))
            text += [(t.upper(), (x, y + 13 * k, 9 * len(t), 9)) for k, t in enumerate(name.split(" ", 1))]
            if i == at and part < 1:
                box(x - 45, x - 44, y - 90, y + 40, (110, 170, 60))
        text.append(("4.", (1300, 525, 12, 10)))                                # a speck
        text += [("Shard pub_test_000 Server FPS 29.8", (1340 + 20 * (k % 3), 5 + 13 * k, 210, 11)) for k in range(30 if info else 0)]        # r_displayinfo
        if tilt:                                                            # what Windows says when it takes the page for tilted
            a = math.radians(tilt)
            for k, (t, (x, y, bw, bh)) in enumerate(text):
                dx, dy = x + bw / 2 - w / 2, y + bh / 2 - h / 2
                hh = bh * math.cos(a) + bw * abs(math.sin(a))
                text[k] = (t, [round(w / 2 + dx * math.cos(a) + dy * math.sin(a) - bw / 2), round(h / 2 - dx * math.sin(a) + dy * math.cos(a) - hh / 2), bw, round(hh)])
        return text, px, w, h

    def test_the_pages_beta_51_could_not_read(self):
        """full bars that are nearly white, a page that is taken for tilted, a speck between the cards, display info over the page"""
        for faction, at, part in (("Covalex", 7, 1), ("Headhunters", 3, .06), ("United Wayfarers Club", 6, 1), ("Bounty Hunters Guild", 3, .96), ("Bit Zeros", 0, .3)):
            for tilt, info in ((0, False), (3.2, False), (-2, False), (0, True)):
                t, px, w, h = self.drawn(faction, at, part, tilt, info)
                got = d.read(sc_screen.level(t, w, h, tilt), px, w, h, LADDERS)
                self.assertEqual([(q["faction"], q.get("rank")) for q in got], [(faction, LADDERS[faction][at][0])], tilt)
                self.assertAlmostEqual(got[0]["part"], part, delta=.02)

    def test_tilted_text_goes_back(self):
        raw = json.dumps({"l": [{"t": "A", "r": [976, 680, 116, 20]}, {"t": "B", "r": [1943, 626, 34, 15]}], "a": 3.2}).encode()
        got = sc_screen.lines_of(raw, (2560, 1440))
        self.assertLess(abs(got[0][1][1] - got[1][1][1]), 8)               # one row of cards again
        self.assertEqual([r for _, r in sc_screen.lines_of(raw)], [[976, 680, 116, 20], [1943, 626, 34, 15]])        # the other readers get what they always got
        self.assertEqual(sc_screen.lines_of(b'{"l":[{"t":"A","r":[1,2,3,4]}],"a":0}', (100, 100)), [("A", [1, 2, 3, 4])])

    def test_mobiglas_with_another_app(self):
        row = [(t, (50 * i, 600 + i % 3, 40, 10)) for i, t in enumerate(("HOME", "HEALTH", "COMMS", "MAPS", "ASSETS"))]
        self.assertTrue(d.in_glas(row))
        self.assertFalse(d.in_glas(row[:3]))
        self.assertFalse(d.in_glas([(t, (x, 90 * i, w, h)) for i, (t, (x, _, w, h)) in enumerate(row)]))

    def test_sections(self):
        self.assertEqual([d.section(f, LADDERS) for f in ("Red Wind Linehaul", "Red Wind Linehaul (Standing)", "Foxwell Enforcement", "Foxwell Enforcement (Security)")], ["Hauling", "Standing", "Standing", "Security"])


class Scroll(unittest.TestCase):
    """The user's reading of 2026-12-30, 20:54: seven factions asked for a second section, six of them have none"""
    SEVEN = ("Cornerstone Developments", "Rayari Incorporated", "Shubin Interstellar", "United Resource Workers", "United Wayfarers Club", "Wikelo Emporium", "Red Wind Linehaul")

    def setUp(self):
        self.said, self.t = [], 1000.0
        self.r = d.Reader(LADDERS, ocr=mock.Mock, window=lambda: None, shot=None, said=self.said.append, clock=lambda: self.t)

    def look(self, faction, more=None, n=3, bad=False):
        row = {"title": d.base(faction), "track": "Standing", "faction": faction}
        for _ in range(n):
            self.r.take([dict(row, why="part") if bad else dict(row, rank="Applicant", part=.5, rep=1, span=2)], more)

    def test_only_where_a_second_section_is_known(self):
        self.r.want = ["Covalex", *self.SEVEN]
        for f in self.SEVEN[:-1]:
            self.look(f, True)
        self.look("Red Wind Linehaul (Standing)", True)
        p = self.r.progress()
        self.assertEqual(p["of"], 8)
        self.assertEqual((p["n"], [(h["name"], h["miss"]) for h in p["half"]]), (7, [("Red Wind Linehaul", "Hauling")]))
        self.assertEqual(self.said, ["read"] * 6 + ["scroll"])

    def test_a_page_that_cannot_be_read_asks_for_nothing(self):
        """United Wayfarers Club: unread and a false scroll bar gave "Standing is missing" without a word on what was read"""
        self.look("United Wayfarers Club", True, 6, bad=True)
        self.look("Red Wind Linehaul (Standing)", True, 6, bad=True)
        p = self.r.progress()
        self.assertEqual((p["n"], p["half"], p["here"]), (0, [], None))

    def test_opened_and_not_read_is_not_called_not_opened(self):
        self.r.want, self.r.state = ["Covalex", "Headhunters"], "page"
        self.look("Covalex", bad=True, n=2)
        self.assertEqual((self.r.progress()["now"], self.r.progress()["left"]), ({"name": "Covalex", "ok": False}, ["Covalex", "Headhunters"]))
        self.look("Covalex", bad=True, n=2)
        self.assertEqual((self.r.progress()["seen"], self.r.progress()["left"], self.r.progress()["of"]), ([], ["Headhunters"], 2))      # still open
        self.r.take([])
        self.assertEqual((self.r.progress()["seen"], self.r.progress()["left"], self.r.progress()["n"]), (["Covalex"], ["Headhunters"], 0))
        self.look("Covalex", n=2)
        p = self.r.progress()
        self.assertEqual((p["seen"], p["now"], p["n"], p["of"]), ([], {"name": "Covalex", "ok": True}, 1, 2))
        self.look("Red Wind Linehaul (Standing)", True)             # read, though a second section follows
        self.assertEqual(self.r.progress()["now"], {"name": "Red Wind Linehaul", "ok": True})

    def test_read_stays_until_the_next_page(self):
        self.r.want = ["Covalex", "Headhunters"]
        self.look("Covalex")
        self.r.take([])                                             # a menu, another app, the desktop
        self.assertEqual(self.r.progress()["now"], {"name": "Covalex", "ok": True})
        self.look("Headhunters", n=1)
        self.assertEqual(self.r.progress()["now"], {"name": "Headhunters", "ok": False})
        self.r.take([])
        self.assertIsNone(self.r.progress()["now"])                 # nothing to keep open any more

    def test_a_false_look_corrects_itself(self):
        self.look("Eckhart Security", None)
        self.look("Eckhart Security", True, 1)
        self.assertEqual(self.r.progress()["half"], [])             # one look is none
        self.look("Eckhart Security", True, 2)
        self.assertEqual(len(self.r.progress()["half"]), 1)
        self.look("Eckhart Security", False, 4)                     # scrolled to the end: there is a bar
        self.assertEqual(len(self.r.progress()["half"]), 1)
        self.look("Eckhart Security", None, 3)
        self.assertEqual((self.r.progress()["half"], self.r.progress()["n"]), ([], 1))

    def test_a_faction_csr_knew_nothing_of(self):
        self.r.want = ["Covalex"]
        self.look("Bit Zeros")
        p = self.r.progress()
        self.assertEqual((p["n"], p["of"], p["left"], self.said), (1, 2, ["Covalex"], ["read"]))
        self.look("Vaughn", bad=True, n=5)
        self.r.take([])
        self.assertEqual((self.r.progress()["n"], self.r.progress()["of"], self.r.progress()["seen"]), (1, 3, ["Vaughn"]))

    def test_both_sections_read(self):
        self.look("Red Wind Linehaul (Standing)", True)
        self.look("Red Wind Linehaul", False)
        self.assertEqual((self.r.progress()["n"], self.r.progress()["half"]), (1, []))

    def test_scrolling_takes_nothing_back(self):
        """The user, 2026-12-30: both sections were read, then the top one was missing again and the count went down"""
        for top, low, names in (("Red Wind Linehaul (Standing)", "Red Wind Linehaul", ("Standing", "Hauling")), ("Foxwell Enforcement", "Foxwell Enforcement (Security)", ("Standing", "Security"))):
            title, count = d.base(top), []
            self.setUp()
            self.look("Covalex")

            def see(faction, track, good, more, n=6):
                row = {"title": title, "track": track, **({"faction": faction} if faction else {})}
                for _ in range(n):
                    self.r.take([dict(row, rank="Applicant", part=.5, rep=7, span=2) if good else dict(row, why="part" if faction else "unknown")], more)
                    count.append(self.r.progress()["n"])
            see(top, names[0], True, True)
            for track in (names[0], "", "Stand Ng"):                # halfway: the heading is cut, gone or misread
                see(top, track, False, True)
                see(None, track, False, False)
                see(low, track, False, False)
            see(low, names[1], True, False)
            for track in (names[1], "", "Haul Ng"):                 # and back up
                see(low, track, False, True)
                see(None, track, False, True)
                see(top, track, False, True)
            p = self.r.progress()
            self.assertEqual((p["n"], p["half"], p["here"], p["seen"]), (2, [], None, []), title)
            self.assertEqual(count, sorted(count))
            self.assertEqual({r["faction"] for r in self.r.answer()["rows"]}, {"Covalex", top, low})
            self.assertEqual([r["rep"] for r in self.r.answer()["rows"] if r["title"] == title], [7, 7])

    def test_a_newer_reading_counts(self):
        self.look("Covalex")
        self.r.take([{"title": "Covalex", "track": "Hauling", "faction": "Covalex", "rank": "Applicant", "part": .9, "rep": 9, "span": 2}] )
        self.assertEqual(self.r.answer()["rows"][0]["rep"], 1)      # one look is none
        self.r.take([{"title": "Covalex", "track": "Hauling", "faction": "Covalex", "rank": "Applicant", "part": .9, "rep": 9, "span": 2}] )
        self.assertEqual([r["rep"] for r in self.r.answer()["rows"]], [9])

    def test_a_reloaded_page_goes_on_where_it_was(self):
        with mock.patch.object(d.threading, "Thread"):
            self.r.start(want=["Covalex"])
            self.look("Covalex")
            self.r.stop()                                           # the page is gone, nobody pressed Discard
            self.r.start(want=["Covalex"])
            self.assertEqual(self.r.progress()["n"], 1)
            self.r.stop(True)                                       # Discard, or saved
            self.r.start(want=["Covalex"])
            self.assertEqual(self.r.progress()["n"], 0)
            self.look("Covalex")
            self.r.stop()
            self.t += d.KEEP_S + 1
            self.r.start(want=["Covalex"])
            self.assertEqual(self.r.progress()["n"], 0)             # another evening


class FactionList(unittest.TestCase):
    """The list on the left of the page is the player's own: what is on it counts, what would stand between two rows and doesn't is not asked for"""
    KNOWN = ("Adagio Holdings", "Bit Zeros", "Bounty Hunters Guild", "Cornerstone Developments", "Covalex", "Eckhart Security", "Headhunters")

    def setUp(self):
        self.said = []
        self.r = d.Reader({f: [["Applicant", 0]] for f in self.KNOWN}, ocr=mock.Mock, window=lambda: None, shot=None, said=self.said.append)

    @staticmethod
    def lines(names, step=150):
        return [("DOSSIER", (1000, 100, 90, 14))] + [(n.upper(), (560, 200 + step * i, 260, 16)) for i, n in enumerate(names)]

    def see(self, *names, n=2):
        for _ in range(n):
            self.r.listing(d.listed(self.lines(names), self.r.ladders))

    def test_rows(self):
        got = d.listed(self.lines(["Adagio Holdings", "Somebody Else", "Covalex Independent Contractors", "Headhunters"]) + [("HEADHUNTERS", (400, 655, 60, 16)), ("COVALEX", (1500, 300, 90, 16))], self.r.ladders)
        self.assertEqual([n for n, _ in got], ["Adagio Holdings", "Covalex", "Headhunters"])
        self.assertEqual(d.listed([("COVALEX", (560, 200, 90, 16))], self.r.ladders), [])

    def test_one_more_and_one_less(self):
        self.r.want = ["Adagio Holdings", "Bit Zeros", "Bounty Hunters Guild", "Headhunters"]
        four = ("Adagio Holdings", "Bounty Hunters Guild", "Cornerstone Developments", "Covalex")
        self.see(*four, n=1)
        self.assertEqual(self.r.progress()["of"], 4)                # one look is none
        self.see(*four)
        p = self.r.progress()
        self.assertEqual((p["of"], p["left"]), (5, ["Adagio Holdings", "Bounty Hunters Guild", "Cornerstone Developments", "Covalex", "Headhunters"]))

    def test_seen_later_it_is_back(self):
        self.r.want = ["Bit Zeros"]
        self.see("Adagio Holdings", "Bounty Hunters Guild", "Cornerstone Developments", "Covalex")
        self.assertNotIn("Bit Zeros", self.r.progress()["left"])
        self.see("Adagio Holdings", "Bit Zeros", "Bounty Hunters Guild", "Cornerstone Developments")
        self.assertIn("Bit Zeros", self.r.progress()["left"])

    def test_a_row_that_was_not_recognized_is_no_gap(self):
        self.r.want = ["Bit Zeros"]
        self.see("Adagio Holdings", "B1? ?ER0", "Bounty Hunters Guild", "Cornerstone Developments", "Covalex")
        self.assertIn("Bit Zeros", self.r.progress()["left"])

    def test_favorites_stand_first_and_say_nothing(self):
        self.r.want = ["Bit Zeros"]
        self.see("Adagio Holdings", "Bounty Hunters Guild", "Covalex", "Headhunters")
        self.see("Covalex", "Headhunters", "Adagio Holdings", "Bounty Hunters Guild")
        self.assertIn("Bit Zeros", self.r.progress()["left"])

    def test_all_needs_what_is_on_the_list(self):
        self.r.want = ["Covalex"]
        self.see("Bounty Hunters Guild", "Cornerstone Developments", "Covalex", "Eckhart Security")
        row = {"title": "Covalex", "track": "", "faction": "Covalex", "rank": "Applicant", "part": .5, "rep": 1, "span": 2}
        for _ in range(2):
            self.r.take([row])
        self.assertEqual((self.said, self.r.progress()["n"], self.r.progress()["of"]), (["read"], 1, 4))


class ReadNow(unittest.TestCase):
    """The key for a page that isn't read. Nothing is saved that two looks don't agree on"""

    def setUp(self):
        self.t, self.r = 0.0, d.Reader(LADDERS, ocr=mock.Mock, window=lambda: None, shot=None, now=lambda: self.t)
        self.r.on, self.r.want = True, ["Covalex"]

    def look(self, n=1, more=None, state="page", secs=.7, **k):
        """k: why, or rank and part. Without a faction: faction=None"""
        for _ in range(n):
            row = dict({"title": "Covalex", "track": "Hauling", "faction": "Covalex"}, **k)
            if "rank" in k:
                row.update(rep=int(1000 * k["part"]), span=1000)
            seen = [row] if state == "page" else []
            self.r.take(seen, more)
            self.r._clock(state, seen, more)
            self.t += secs

    def help(self):
        return self.r.progress()["help"]

    def test_from_five_seconds_on_with_what_is_missing(self):
        for why, more, word in (("unknown", None, "ranks"), ("part", None, "bars"), ("part", True, "scroll")):
            self.setUp()
            self.look(5, more, why=why)
            self.assertIsNone(self.help())
            self.look(3, more, why=why)
            self.assertEqual(self.help(), {"busy": False, "why": word, "failed": ""})

    def test_no_faction_seen(self):
        self.look(2, rank="Member", part=.5)
        self.look(4, state="glas")
        self.assertEqual((self.help(), self.r.progress()["now"]["ok"]), (None, True))       # the last one still stands there
        self.look(4, state="glas")
        self.assertEqual((self.help()["why"], self.r.progress()["now"]), ("faction", None))
        self.look(1, state="other")                                 # mobiGlas is closed
        self.assertIsNone(self.help())

    def test_the_clock_begins_anew_on_another_page(self):
        self.look(6, why="part")
        self.look(3, title="Headhunters", faction="Headhunters", why="part")
        self.assertIsNone(self.help())

    def test_read(self):
        self.look(8, why="part")
        self.assertTrue(self.r.press())
        self.assertEqual(self.help(), {"busy": True})
        self.look(2, rank="Member", part=.5)
        self.assertEqual((self.help(), self.r.progress()["now"]), (None, {"name": "Covalex", "ok": True}))

    def test_not_read_and_not_sure(self):
        self.look(8, why="part")
        self.r.press()
        self.look(d.BURST, why="part")
        self.assertEqual(self.help(), {"busy": False, "why": "bars", "failed": "none"})
        self.r.press()
        for k in range(d.BURST):
            self.look(rank="Member", part=.2 + .5 * (k % 2))
        self.assertEqual((self.help()["failed"], self.r.answer()["rows"][0].get("rep")), ("unsure", None))

    def test_only_while_a_page_is_open(self):
        self.assertFalse(self.r.press())
        self.look(1, state="other")
        self.assertFalse(self.r.press())
        self.r.on = False
        self.look(1, why="part")
        self.assertFalse(self.r.press())

    def test_the_second_section_at_the_end_of_the_page(self):
        """Scroll Down would be wrong there, that section is the one that isn't read"""
        self.look(3, True, title="Red Wind Linehaul", faction="Red Wind Linehaul (Standing)", rank="Applicant", part=.5)
        self.assertTrue(self.r.progress()["here"])
        self.look(9, False, title="Red Wind Linehaul", faction="Red Wind Linehaul", why="part")
        p = self.r.progress()
        self.assertEqual((p["here"], p["now"], p["help"]["why"]), (None, {"name": "Red Wind Linehaul", "ok": False}, "scroll"))

    def test_the_looks_come_at_once_and_in_two_sizes(self):
        sizes, slept, t = [], [], [0.0]
        r = d.Reader(LADDERS, ocr=mock.Mock, window=lambda: (0, 0, 3840, 2160), shot=lambda x, y, w, h, tw, th: sizes.append(th) or b"", now=lambda: t[0])
        r.ocr = lambda: mock.Mock(ready=True, read=lambda *a: [(n, (50 * i, 900, 40, 10)) for i, n in enumerate(("HOME", "HEALTH", "COMMS", "MAPS"))])

        def sleep(s):
            slept.append(s)
            t[0] += s
            if len(slept) == 1:
                r.press()
            if len(slept) == 9:
                r.stop()
        r.sleep = sleep
        with mock.patch.object(d.threading, "Thread"):
            r.start()
        r.run(r.run_no)
        self.assertEqual(sizes[0], d.TALL)
        self.assertEqual(sorted(sizes[1:7]), [d.TALL] * 3 + [2160] * 3)
        self.assertEqual((slept[0], slept[8], max(slept[1:6])), (d.LOOK_S, d.LOOK_S, .05))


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
        return [{k: v for k, v in r.items() if k != "at"} for r in self.r.answer()["rows"]]

    def test_what_is_missing_and_what_is_heard(self):
        said, two = [], {"Acme": 1, "Acme (Standing)": 1, "Bolt": 1}
        q = d.Reader({"Acme": [["Rookie", 0]], "Acme (Standing)": [["Applicant", 0]], "Bolt": [["Applicant", 0]], "Cord": [["Applicant", 0]]}, ocr=mock.Mock, window=lambda: None, shot=None, said=said.append, clock=lambda: 77.0)
        q.want = ["Acme", "Bolt"]
        now = lambda: {k: v for k, v in q.progress().items() if k not in ("seen", "now", "help")}
        self.assertEqual(now(), {"n": 0, "of": 2, "here": None, "half": [], "left": ["Acme", "Bolt"]})
        look = lambda f, title, more=False: [q.take([self.row(faction=f, title=title, track="")], more) for _ in range(3)]
        look("Acme (Standing)", "Acme", True)
        half = {"name": "Acme", "have": "Standing", "miss": "Hauling"}
        self.assertEqual((said, now()), (["scroll"], {"n": 1, "of": 2, "here": half, "half": [half], "left": ["Bolt"]}))
        look("Bolt", "Bolt")
        self.assertEqual((said, now()), (["scroll", "read"], {"n": 2, "of": 2, "here": None, "half": [half], "left": []}))
        look("Acme (Standing)", "Acme", True)                       # back on it: it is on the screen again, one tone was enough
        self.assertEqual((said, q.progress()["here"]), (["scroll", "read"], half))
        look("Acme", "Acme")
        self.assertEqual((said, now()), (["scroll", "read", "all"], {"n": 2, "of": 2, "here": None, "half": [], "left": []}))
        look("Cord", "Cord")                                        # one more than CSR knew of
        self.assertEqual((said[-1], q.progress()["of"], q.answer()["rows"][0]["at"]), ("read", 3, 77.0))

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
        t, seen, noted, name = [0.0], [], [], "foxwell_security"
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
        r = d.Reader(LADDERS, ocr=Eye, window=window, shot=lambda *a: px, sleep=sleep, now=lambda: t[0], note=lambda c: noted.append(c))
        with mock.patch.object(d.threading, "Thread"):
            r.start()
        r.run(r.run_no)
        r.noted = noted
        return r, seen, made

    def test_states_and_rows(self):
        r, seen, made = self.run_it([None, "x", "page", "page"])
        self.assertEqual(seen, ["away", "other", "page", "page"])
        self.assertEqual([q["rank"] for q in r.answer()["rows"]], ["Jr. Security Contractor"])
        self.assertTrue(all(e.closed for e in made))
        self.assertEqual({k: v for k, v in r.noted[0].items() if k != "secs"}, {"looks": 3, "page": 2, "half": 0, "bars": 0, "names": 0, "away": 1, "read": 1, "seen": 0, "left": 0})
        with mock.patch.object(d.threading, "Thread"):
            r.start(keep=True)
            self.assertEqual(len(r.answer()["rows"]), 1)
            r.stop(True)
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
                  mock.patch.object(sc_stats, "load_archive", lambda *a, **k: runs), mock.patch.object(sc_stats, "_RANKS", None),
                  mock.patch.object(sc_stats, "_RANKS_FOR", {}), mock.patch.object(sc_stats, "_RANKS_MARK", {"id": 0, "what": "", "held": [], "out": []})):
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

    def test_a_faction_without_a_contract_is_saved(self):
        fac = "Bit Zeros"
        with mock.patch.dict(sc_stats.MIS.factions, {fac: {"l": LADDERS[fac], "c": 21151}}):
            before = sc_stats.save_own_rep({"channel": "LIVE", "account": "Pilot", "faction": fac, "rep": ""})["plan"]["rep"][fac]
            got = self.save([fac, 105])
            self.assertEqual((before["done"], before["entry"], got["ok"], got["plan"]["rep"][fac]["have"], self.own()[fac]["read"]), (0, None, True, 105, True))

    def test_a_lower_rank_that_was_ticked_holds(self):
        self.assertEqual(self.save(["Acme", 200])["plan"]["rep"]["Acme"]["have"], 200)
        self.assertEqual(sc_stats.save_own_rep({"channel": "LIVE", "account": "Pilot", "faction": "Acme", "rep": 200})["plan"]["rep"]["Acme"]["have"], 300)     # typed, the count wins

    def test_what_comes_after_the_reading(self):
        own = {"Acme": {"rep": 400, "counted": 600, "at": "2026-05-10T12:00:00", "read": True}}
        self.assertEqual(sc_plan.rep_have("Acme", sc_plan.KnownRep({"Acme": 660}), own), (460, "entry"))
        rank = lambda at: sc_plan.KnownRep({"Acme": 600}, {"Acme": {"rep": 500, "at": at}})
        self.assertEqual(sc_plan.rep_have("Acme", rank("2026-05-09T12:00:00"), own)[0], 400)

    def test_refused_and_nothing_saved(self):
        for ranks in ([], [["Acme", None]], [["Acme"]], ["Acme"], [["Acme", "x"]]):
            self.assertFalse(self.save(*ranks)["ok"], ranks)
        self.assertFalse(self.save(["Acme", 5], account="Nobody")["ok"])
        self.assertFalse(sc_stats.ranks_do([1])["ok"])
        self.assertEqual(self.own(), {})

    def test_undo_brings_back_counted_and_typed(self):
        page = {"channel": "LIVE", "account": "Pilot"}
        sc_stats.save_own_rep(dict(page, faction="Acme", rep=700))
        typed = self.own()["Acme"]
        self.save(["Acme", 1650])
        self.save(["Acme", 900], anyway=True)
        self.assertEqual(self.own()["Acme"]["rep"], 900)
        got = sc_stats.ranks_do(dict(page, do="undo"))
        self.assertEqual((got["ok"], self.own()["Acme"], got["plan"]["rep"]["Acme"]["have"]), (True, typed, 700))
        self.assertFalse(sc_stats.ranks_do(dict(page, do="undo"))["ok"])        # once
        sc_stats.save_own_rep(dict(page, faction="Acme", rep=""))
        self.save(["Acme", 200])
        got = sc_stats.ranks_do(dict(page, do="undo"))
        self.assertEqual((self.own(), got["plan"]["rep"]["Acme"]["have"]), ({}, 300))
        self.assertFalse(sc_stats.ranks_do({"do": "undo", "channel": "LIVE", "account": "Nobody"})["ok"])

    def test_a_reading_below_a_proven_rank_is_held_back(self):
        known = sc_plan.KnownRep({"Acme": 300}, {"Acme": {"rep": 500, "standing": "Junior", "at": "2026-05-05T10:00:00", "reason": ""}})
        with mock.patch.object(sc_stats, "known_rep", lambda s: known):
            got = self.save(["Acme", 200])
            self.assertEqual((got["ok"], got["held"], self.own()), (True, [{"faction": "Acme", "rep": 200, "standing": "Junior"}], {}))
            self.assertEqual(self.save(["Acme", 500])["held"], [])
            known.proven["Acme"]["rep"] = 520                                # the same rank is no contradiction, whatever the numbers say
            self.assertEqual(self.save(["Acme", 510])["held"], [])
            known.proven["Acme"]["rep"] = 500
            self.assertEqual((self.save(["Acme", 200], anyway=True)["held"], self.own()["Acme"]["rep"]), ([], 200))
            known.proven["Acme"]["at"] = "2999-01-01T00:00:00"               # accepted after the reading
            self.assertEqual(self.save(["Acme", 210])["held"], [])

    def test_counts_from_the_reading_not_from_done(self):
        r = d.Reader(LADDERS, ocr=mock.Mock, window=lambda: None, shot=None)
        r.rows["Acme"] = {"faction": "Acme", "title": "Acme", "track": "", "rank": "B", "rep": 1650, "at": 1780000000.0}
        with mock.patch.object(sc_stats, "_RANKS", r):
            self.save(["Acme", 1650])
        self.assertEqual(self.own()["Acme"]["at"], sc_stats.datetime.fromtimestamp(1780000000).isoformat(timespec="seconds"))

    def test_the_key_from_kestrel_and_the_guide(self):
        self.assertEqual(sc_stats.ranks_press(), {"ok": False})
        with mock.patch.object(d.threading, "Thread"):
            sc_stats.ranks_do({"do": "start"})
        sc_stats._RANKS._clock("glas", [], None)
        self.assertEqual(sc_stats.ranks_press({}), {"ok": True})
        self.assertEqual(sc_stats.ranks_do({"do": "press"})["progress"]["help"], {"busy": True})

    def test_the_tone_switch(self):
        with mock.patch.object(sc_stats.sc_sound, "play") as p:
            sc_stats._rank_tone("read")
            self.assertFalse(sc_stats.ranks_do({"do": "tone", "on": False})["tone"])
            sc_stats._rank_tone("all")
            self.assertFalse(sc_stats.ranks_do({"do": "tone", "on": "x"})["ok"])
        self.assertEqual([c.args[0]["cue"] for c in p.call_args_list], ["rk_read"])

    def test_tones_are_soft_and_low(self):
        """slow notes under 700 Hz, no click at either end"""
        for c in sc_stats.sc_sound.MADE:
            a, rate = sc_stats.sc_sound.tones(c), sc_stats.sc_sound.RATE
            hz = sum(x < 0 <= y for x, y in zip(a, a[1:])) / (len(a) / rate)
            self.assertTrue(180 < hz < 700 and .5 < len(a) / rate < 2 and max(map(abs, a)) < 16000 and max(map(abs, a[:40])) < 700 and abs(a[-1]) < 300, (c, hz))
        self.assertTrue(sc_stats.sc_sound.cue_file("rk_read", self.dir.name).endswith(".wav"))

    def test_kestrel_gets_it_only_while_reading(self):
        self.assertIsNone(sc_stats.ranks_live())
        with mock.patch.object(d.threading, "Thread"):
            sc_stats.ranks_do({"do": "start", "want": ["Acme", "Nobody", 5]})
            self.assertEqual(sc_stats.ranks_live(), {"n": 0, "of": 1, "here": None, "half": [], "seen": [], "now": None, "help": None, "left": ["Acme"], "state": "away",
                                                     "on": True, "new": 0, "save": False})
            sc_stats.ranks_do({"do": "stop"})
        self.assertIsNone(sc_stats.ranks_live())

    def reading(self, *rows, account="Pilot"):
        """A reading for this account, with these factions read"""
        with mock.patch.object(d.threading, "Thread"):
            got = sc_stats.ranks_do({"do": "start", "channel": "LIVE", "account": account, "want": ["Acme"]})
        for f, rep in rows:
            sc_stats._RANKS.rows[f] = {"faction": f, "title": d.base(f), "track": "", "rank": "B", "rep": rep, "at": 1780000000.0}
            sc_stats._RANKS.loose = sc_stats.time.time()
        return got

    def test_save_and_undo_on_kestrel(self):
        self.assertFalse(sc_stats.ranks_tablet({"do": "save"})["ok"])
        self.reading(("Acme", 1650))
        self.assertEqual([sc_stats.ranks_live()[k] for k in ("on", "new", "save")], [True, 1, True])
        self.assertEqual(sc_stats.ranks_tablet({"do": "save"}), {"ok": True, "did": "saved", "n": 1, "held": [], "out": []})
        self.assertEqual((self.own()["Acme"]["rep"], sc_stats.ranks_live(), sc_stats.ranks_state()["mark"]["what"]), (1650, None, "saved"))
        self.assertEqual(sc_stats.ranks_tablet({"do": "undo"}), {"ok": True, "did": "undone", "n": 0, "held": [], "out": []})
        self.assertEqual((self.own(), sc_stats.ranks_live(), sc_stats.ranks_state()["mark"]["id"]), ({}, None, 2))
        self.assertFalse(sc_stats.ranks_tablet({"do": "undo"})["ok"])
        self.assertEqual(sc_stats.ranks_tablet({"do": "save"})["n"], 1)                     # save again
        self.assertFalse(sc_stats.ranks_tablet({"do": "drop"})["ok"])

    def test_kestrel_holds_back_what_csr_holds_back(self):
        known = sc_plan.KnownRep({"Acme": 300}, {"Acme": {"rep": 500, "standing": "Junior", "at": "2026-05-05T10:00:00", "reason": ""}})
        with mock.patch.object(sc_stats, "known_rep", lambda s: known):
            self.reading(("Acme", 200))
            self.assertEqual(sc_stats.ranks_tablet({"do": "save"}), {"ok": True, "did": "saved", "n": 0, "held": [{"name": "Acme", "needs": "Junior"}], "out": []})
            self.assertEqual(self.own(), {})
            self.assertEqual(sc_stats.ranks_tablet({"do": "anyway"}), {"ok": True, "did": "saved", "n": 1, "held": [], "out": []})
            self.assertEqual(self.own()["Acme"]["rep"], 200)

    def test_one_row_that_cannot_be_stored_never_stops_the_others(self):
        """20 factions, one of them Not Eligible: both ways save 19 and name the one with the reason"""
        names = [f"Fac {i:02}" for i in range(20)]
        more = {f: {"l": [["Not Eligible", -1000], ["Applicant", 0], ["Junior", 500]], "c": 16601} for f in names}
        rows = [(f, -1000 if f == "Fac 07" else 200) for f in names]
        out = [{"faction": "Fac 07", "rep": -1000, "why": "CSR can't save rep below 0."}]
        with mock.patch.dict(sc_stats.MIS.factions, more):
            for way in ("csr", "kestrel"):
                self.reading(*rows)
                p = sc_stats._RANKS.progress()
                self.assertEqual((p["n"], p["half"], sc_stats.ranks_live()["new"]), (20, [], 20))       # it is read
                if way == "csr":
                    got = self.save(*map(list, rows))
                    self.assertEqual((got["ok"], got["held"], got["out"], got["mark"]["out"]), (True, [], out, out))
                else:
                    self.assertEqual(sc_stats.ranks_tablet({"do": "save"}), {"ok": True, "did": "saved", "n": 19, "held": [], "out": [{"name": "Fac 07", "why": "CSR can't save rep below 0."}]})
                self.assertEqual(sorted(self.own()), [f for f in names if f != "Fac 07"], way)
                self.assertIsNone(sc_stats.ranks_live())                                            # nothing waits any more
                self.assertTrue(sc_stats.ranks_do({"do": "undo", "channel": "LIVE", "account": "Pilot"})["ok"])
                self.assertEqual((self.own(), sc_stats._RANKS_MARK["out"]), ({}, []))

    def test_kestrel_names_the_kind_of_rep(self):
        low = [["Not Eligible", -1000], ["Rookie", 0]]
        with mock.patch.dict(sc_stats.MIS.factions, {"Cov": {"l": low, "c": 9}, "Cov (Standing)": {"l": [["Applicant", 0]], "c": 9}}):
            self.reading(("Cov", -1000), ("Cov (Standing)", 5), ("Acme", 1650))
            got = sc_stats.ranks_tablet({"do": "save"})
        self.assertEqual((got["n"], [q["name"] for q in got["out"]]), (2, ["Cov Hauling"]))

    def test_other_rows_that_are_refused(self):
        got = self.save(["Acme", 5], ["Nobody", 5])
        self.assertEqual((got["ok"], got["out"], self.own()["Acme"]["rep"]), (True, [{"faction": "Nobody", "rep": 5, "why": "Unknown faction."}], 5))
        got = self.save(["Acme", -4])
        self.assertEqual((got["ok"], [q["why"] for q in got["out"]], self.own()["Acme"]["rep"]), (True, ["CSR can't save rep below 0."], 5))
        self.assertFalse(self.save(["Acme", 10 ** 9], anyway=True)["ok"])                           # typed: the field says what is wrong

    def test_only_for_the_account_it_was_started_for(self):
        self.reading(("Acme", 1650))
        sc_stats.ranks_tablet({"do": "save", "channel": "LIVE", "account": "Other", "ranks": [["Acme", 5]]})
        self.assertEqual((self.own()["Acme"]["rep"], sc_plan.own_rep(sc_stats.load_config(), "Other")), (1650, {}))
        self.reading(("Acme", 1700))
        with mock.patch.object(sc_stats, "_owned_account", lambda b: ("LIVE", "Other", "Other", [])):
            got = self.reading(account="Other")
        self.assertEqual((got["ok"], got["other"], got["account"], got["unsaved"]), (False, True, "Pilot", 1))
        self.assertEqual(sc_stats._RANKS.good(), [("Acme", 1700)])
        self.reading(account="Nobody")                                                      # an account CSR doesn't have: nothing to save it to
        self.assertEqual((sc_stats.ranks_live()["save"], sc_stats.ranks_tablet({"do": "save"})["ok"]), (False, False))

    def test_unsaved_rep_outlives_the_reading(self):
        self.reading(("Acme", 1650))
        sc_stats.ranks_do({"do": "stop"})                                                   # the tab was closed
        self.assertEqual([sc_stats.ranks_live()[k] for k in ("on", "new")], [False, 1])
        self.assertEqual((sc_stats.ranks_state()["unsaved"], sc_stats.ranks_state()["account"]), (1, "Pilot"))
        sc_stats._RANKS.loose -= 3 * 3600
        self.assertTrue(self.reading()["ok"])                                               # hours later it is still there
        self.assertEqual(sc_stats._RANKS.good(), [("Acme", 1650)])
        with mock.patch.object(sc_stats, "update_config", lambda **k: None):
            self.assertFalse(sc_stats.ranks_tablet({"do": "save"})["ok"])
        self.assertEqual(sc_stats.ranks_state()["unsaved"], 1)                              # a failed save loses nothing
        self.assertEqual((sc_stats.ranks_tablet({"do": "save"})["n"], self.own()["Acme"]["rep"]), (1, 1650))
        self.reading(("Acme", 1700))
        sc_stats.ranks_do({"do": "stop", "over": True})                                     # discarded
        self.assertEqual((sc_stats.ranks_live(), sc_stats.ranks_state()["unsaved"]), (None, 0))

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
const ROWS=%s; let yes=false, drawn=0, state='page', fail=null, box=null, rows=ROWS, held=[], gone=[], mark=null, refuse=false, prog={n:4,of:4,here:null,half:[],left:[]}; const dayLong=d=>d, OWN=f=>PLAN.rep[f]; const redraw=()=>{drawn++;}, modal=(id,on)=>{ box.on=on; }, setInterval=()=>1, clearInterval=()=>{}, addEventListener=()=>{};
const esc=s=>String(s).replace(/&/g,'&amp;'), attrEsc=esc, fmt=n=>n.toLocaleString('en-US'), plural=(n,w)=>fmt(n)+' '+w+(n===1?'':'s'), coinOf=f=>'<svg></svg>', icon=k=>'', ASK=[], sureOn=()=>null, sureAsk=(o,run)=>{ ASK.push([o.t,o.go,!!o.red]); if(yes) run(); }, FAC_SHORT={}, CSS={escape:s=>s};
const document={activeElement:null,addEventListener(){},body:{append(m){ box=m; }},createElement:()=>({on:false,innerHTML:'',addEventListener(){},contains:()=>false,querySelector:q=>({focus(){},select(){},scrollTop:0})})};
const $=q=>q==='#rkModal'?box:null;
const fetch=async(u,o)=>{ const b=o&&o.body?JSON.parse(o.body):null; if(b) POST.push(b); return {json:async()=>b&&b.do==='save'?(fail?{ok:false,error:fail}:{ok:true,held,out:gone,plan:{rep:{...planOf().rep,...Object.fromEntries(b.ranks.filter(r=>![...held,...gone].some(h=>h.faction===r[0])).map(([f,n])=>[f,{...OWN(f),have:n,now:'Junior'}]))}}}):b&&b.do==='start'&&refuse?{ok:false,other:true,error:'x',rows}:b&&b.do==='undo'?{ok:true,plan:PLAN}:{ok:true,on:true,state,last:'Acme',rows,progress:prog,tone:true,...(mark?{mark}:{}),...(b&&b.do==='plan'?{plan:PLAN}:{})}}; };
""" % (json.dumps(rep), json.dumps({f: {"l": L} for f in rep}), json.dumps(self.ROWS)) + part(steel, "const facBase=", "\n") + "\n" + part(steel, "const facName=", "\n") + "\n" + part(pages, "const repOf=", "// the way from") + "\n" + part(pages, "const repKinds=", "\n") + "\n" + part(pages, "const repKind=", "\n") + sc_csr_ranks.RANKS_JS + """
const text=()=>box.innerHTML.replace(/<[^>]+>/g,' ').replace(/\\s+/g,' ').trim(), click=async d=>{ await rkClick({target:{closest:q=>q==='[data-rkrow]'?(d.row?{dataset:{rkrow:d.row}}:null):(d.rk?{dataset:{rk:d.rk,f:d.f}}:null)}}); };
(async()=>{ const out=await (async()=>{""" + body + "})(); console.log(JSON.stringify(out)); process.exit(0); })();"
        r = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        return json.loads(r.stdout)

    def test_the_first_step_moves_on_by_itself(self):
        a, b, c, post = self.js("rows=[]; state='away'; await rkOpen(); const a=text(); state='glas'; await rkPoll(); const b=text(); state='page'; await rkPoll(); const c=text(); await click({rk:'close'}); return [a,b,c,POST]")
        self.assertIn("Open mobiGlas, Then Rep F1 in the game Game Not in Front", a)
        self.assertIn("mobiGlas Open, Click Rep", b)
        self.assertIn("Click Every Faction Keep each open until the tone Reading", c)
        self.assertEqual(post, [{"do": "start", "keep": False, "want": ["Acme", "Bolt", "Dune", "Fir"], "channel": "LIVE", "account": "Pilot"}, {"do": "stop"}])      # Gum and Cord have no rep

    def test_scroll_down_and_what_is_left(self):
        t = self.js("prog={n:3,of:6,here:{name:'Bolt',have:'Standing',miss:'Hauling'},half:[{name:'Bolt',have:'Standing',miss:'Hauling'}],left:['Fir']}; await rkOpen(); await rkPoll(); return text()")
        self.assertIn("Bolt: Scroll Down Standing is read, Hauling is missing.", t)
        self.assertIn("3 of 6 Factions", t)
        self.assertRegex(t, r"Acme Cord Dune Bolt 1 of 2 Fir")

    def test_a_sign_to_go_on_for_the_open_page(self):
        a, b, c = self.js("""prog={n:1,of:4,here:null,half:[],left:['Gum'],seen:['Fir'],now:{name:'Fir',ok:false}}; await rkOpen(); await rkPoll(); const a=text(); prog.now={name:'Acme',ok:true}; await rkPoll(); const b=text();
          RK.d.tone=false; rkDraw(); return [a,b,text()]""")
        self.assertIn("Fir: Keep Open", a)
        self.assertRegex(a, r"Fir Open Again Gum")
        self.assertIn("Acme: Read Open the next one.", b)
        self.assertIn("Keep each open for 2 seconds", c)

    def test_read_now_in_the_guide(self):
        a, b, c, post = self.js("""prog={n:1,of:4,here:null,half:[],left:[],seen:[],now:{name:'Fir',ok:false},help:{busy:false,why:'bars',failed:''}}; await rkOpen(); await rkPoll(); const a=text(); prog.help={busy:true}; await click({rk:'press'}); const b=text(), p=POST.at(-1);
          prog.help={busy:false,why:'faction',failed:'none'}; prog.now=null; await rkPoll(); return [a,b,text(),p]""")
        self.assertIn("Fir: Keep Open Bars not seen. Read Now", a)
        self.assertIn("Fir: Reading, Keep Open", b)
        self.assertIn("No Faction Seen Open one in Rep. Read Now", c)
        self.assertEqual(post, {"do": "press"})

    def test_done_saves_everything_also_what_is_lower(self):
        t, post, on = self.js("prog={n:3,of:6,here:null,half:[{name:'Bolt',have:'Standing',miss:'Hauling'}],left:['Gum']}; await rkOpen(); await rkPoll(); await click({rk:'done'}); return [text(),POST.at(-1),[box.on,drawn]]")
        self.assertEqual(post, {"do": "save", "channel": "LIVE", "account": "Pilot", "ranks": [["Acme", 1250], ["Bolt", 650], ["Cord", 2000], ["Dune", 1250]]})
        self.assertIn("4 Factions Saved Saved", t)
        self.assertIn("Bolt Hauling Junior 650 1,900", t)
        self.assertIn("Cord Barter & Trade Junior 2,000 \u2013", t.replace("&amp;", "&"))
        self.assertIn("4 Not Read Bolt: scroll down for Hauling. Not opened: Gum. Not readable: Fir. Not in CSR's list: Elm Read These", t)
        self.assertNotRegex(t, "Below|Count")
        self.assertEqual(on, [True, 1])

    def test_held_back_and_saved_anyway(self):
        a, b, post = self.js("held=[{faction:'Bolt',rep:650,standing:'Senior'}]; await rkOpen(); await rkPoll(); await click({rk:'done'}); const a=text(); held=[]; await click({rk:'anyway',f:'Bolt'}); return [a,text(),POST.at(-1)]")
        self.assertIn("3 Factions Saved, 1 Not Saved", a)
        self.assertIn("Bolt Not Saved Read as Junior. A contract you accepted needs Senior. Read Again Save Anyway", a)
        self.assertIn("4 Factions Saved Saved", b)
        self.assertEqual((post["ranks"], post["anyway"]), ([["Bolt", 650]], True))

    def test_a_row_that_cannot_be_stored_is_named(self):
        for way in ("await click({rk:'done'});", "mark={id:3,what:'saved',held:[],out:gone}; await rkPoll();"):
            t, loose = self.js("gone=[{faction:'Bolt',rep:-1000,why:\"CSR can't save rep below 0.\"}]; await rkOpen(); await rkPoll(); " + way + " return [text(),RK.sent.Bolt===650]")
            self.assertIn("3 Factions Saved, 1 Not Saved", t)
            self.assertIn("Bolt Not Saved Read as Junior. CSR can't save rep below 0. Faction Rank", t)     # and no key that would fail
            self.assertNotIn("Bolt Hauling", t)
            self.assertTrue(loose)

    def test_not_saved_names_the_kind_of_rep(self):
        """Covalex has two kinds: its Standing was saved, the Hauling wasn't"""
        t = self.js("PLAN.rep['Bolt (Standing)']=OWN('Bolt'); gone=[{faction:'Bolt',rep:-1,why:'x'}]; held=[{faction:'Acme',rep:1,standing:'Senior'}]; await rkOpen(); await rkPoll(); await click({rk:'done'}); return text()")
        self.assertIn("2 Factions Saved, 2 Not Saved", t)
        self.assertIn("Acme Not Saved Read", t)
        self.assertIn("Bolt Hauling Not Saved Read", t)

    def test_what_was_not_saved_scrolls_with_the_list(self):
        """ten boxes would push the foot out again"""
        h = self.js("gone=[{faction:'Bolt',rep:-1000,why:'x'}]; held=[{faction:'Acme',rep:1,standing:'Senior'}]; await rkOpen(); await rkPoll(); await click({rk:'done'}); return box.innerHTML")
        self.assertTrue(h.index('class="rg-b"') < h.index("Acme Not Saved") < h.index("Bolt Not Saved") < h.index('class="rg-w h"') < h.index('class="rg-f"'))

    def test_typing_the_rep_and_undo(self):
        t, bad, post, end, last = self.js("""await rkOpen(); await rkPoll(); await click({rk:'done'}); await click({row:'Acme'}); const t=box.innerHTML.includes('data-rkform="Acme"');
          const type=v=>rkType({preventDefault(){},target:{closest:()=>({dataset:{rkform:'Acme'},rep:{value:v}})}}); type('abc'); const bad=text(); type('1,300'); await 0; await new Promise(r=>setTimeout(r,5)); const p=POST.at(-1), end=text(); await click({rk:'undo'}); return [t,bad,p,end,[text(),POST.at(-1)]]""")
        self.assertTrue(t)
        self.assertIn("Rep must be a whole number.", bad)
        self.assertEqual((post["ranks"], post["anyway"]), ([["Acme", 1300]], True))
        self.assertIn("Acme Standing Junior 1,300 300", end)                # what was there before the first save
        self.assertIn("Your rep is as it was before.", last[0])
        self.assertEqual(last[1], {"do": "undo", "channel": "LIVE", "account": "Pilot"})

    def test_a_failed_save_can_be_tried_again(self):
        t, on, u = self.js("await rkOpen(); await rkPoll(); fail='Not saved.'; await click({rk:'done'}); const t=text(), o=[box.on,drawn]; fail=null; await click({rk:'save'}); return [t,o,text()]")
        self.assertRegex(t, r"Rep Not Saved Settings File Could Not Be Written What was read is still here\. Try Again Faction Rank Rep Before Acme Standing Junior 1,250 300 Bolt Hauling Junior 650 1,900 .* Cancel$")
        self.assertEqual(on, [True, 0])
        self.assertIn("4 Factions Saved", u)

    def test_a_failure_says_what_to_do_and_has_one_button(self):
        got = self.js("rows=[]; await rkOpen(); const out=[]; for(const s of ['none','fail','late']){ state=s; RK.step='open'; await rkPoll(); out.push(text()); } return out")
        for t, words in zip(got, ("Windows Has No Text Recognition Add English in the Windows settings under Language.", "No Picture of the Game Bring the game to the front.", "Reading Ended What was read is still here.")):
            self.assertIn(words + " Try Again", t)
            self.assertEqual(t.count("Try Again"), 1)

    def test_what_was_read_is_not_thrown_away_unasked(self):
        a, b, c, d_, e = self.js("""rows=[]; await rkOpen(); await click({rk:'close'}); const a=[ASK.length,box.on]; rows=ROWS; await rkOpen(); await rkPoll(); await click({rk:'close'}); const b=[ASK.slice(),box.on]; rkCancel(); const c=[ASK.length,box.on];
          yes=true; await click({rk:'close'}); const d=[ASK.length,box.on,POST.at(-1)]; ASK.length=0; await rkOpen(); await rkPoll(); await click({rk:'done'}); await click({rk:'more'}); await click({rk:'close'}); return [a,b,c,d,[ASK.length,box.on]]""")
        self.assertEqual(a, [0, False])                             # nothing read
        self.assertEqual(b, [[["Discard Rep of 4 Factions?", "Discard", True]], True])
        self.assertEqual(c, [2, True])                              # Escape
        self.assertEqual(d_, [3, False, {"do": "stop", "over": True}])
        self.assertEqual(e, [0, False])                             # all of them are saved already

    def test_everything_read_says_that_it_is_not_saved(self):
        a, b, c = self.js("""prog.now={name:'Dune',ok:true}; state='away'; await rkOpen(); RK.step='click'; await rkPoll(); const a=text(); prog.now={name:'Dune',ok:false}; prog.help={busy:false,why:'bars',failed:''}; await rkPoll(); const b=text(); prog={n:3,of:4,here:null,half:[],left:[]}; await rkPoll(); return [a,b,text()]""")
        self.assertRegex(a, "Save Your Rep Game Not in Front All 4 Factions Read Not saved yet.")
        self.assertNotIn("Click Each One", a)                       # no picture any more
        self.assertRegex(a, "Cancel Save$")
        self.assertIn("Dune: Keep Open", b)
        self.assertNotIn("All ", c)

    def test_rep_of_another_account_is_not_offered_here(self):
        t, n = self.js("refuse=true; await rkOpen(); return [text(),box.innerHTML.split('data-rk=\"done\" disabled').length-1]")
        self.assertIn("Rep of Another Account Not Saved", t)
        self.assertEqual(n, 1)

    def test_the_guide_follows_kestrel(self):
        a, b, post = self.js("""mark={id:7,what:'saved',held:[]}; await rkOpen(); await rkPoll(); const s=RK.step; mark={id:8,what:'saved',held:[{faction:'Bolt',rep:650,standing:'Senior'}]}; await rkPoll(); const a=[s,text()]; mark={id:9,what:'undone',held:[]}; await rkPoll(); return [a,text(),POST.map(p=>p.do)]""")
        self.assertEqual(a[0], "click")                              # an older save is not news
        self.assertIn("3 Factions Saved", a[1])
        self.assertIn("Bolt Not Saved Read as Junior.", a[1])
        self.assertIn("Your rep is as it was before.", b)
        self.assertEqual(post, ["start", "plan", "plan"])            # nothing is saved a second time

    def test_the_list_gives_way_and_not_the_foot(self):
        """20 factions pushed Cancel and Done out of the guide. Measured in the browser with 1 to 28 factions, this holds the rule"""
        css = sc_csr_ranks.RANKS_CSS
        self.assertRegex(css, r"\.rg-c\{[^}]*overflow:auto[^}]*flex:0 1 auto!important;min-height:0\}")
        self.assertIn(".rg-r>*{flex:none}", css)
        self.assertIn("max-height:25vh", css)

    def test_nothing_saved_without_done(self):
        self.assertEqual([p["do"] for p in self.js("yes=true; await rkOpen(); await rkPoll(); await click({rk:'close'}); return POST")], ["start", "stop"])


if __name__ == "__main__":
    unittest.main()
