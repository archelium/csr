"""Markers and orders: whose list counts, how long they live, taken finds, and nothing odd from a message."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_squad_marks as mk  # noqa: E402

A, B, C = "aaaaaa", "bbbbbb", "cccccc"
AT = (0.0, 600.0, 800.0)            # on Nyx I, 1,000 km from its middle
NUM = {A: 1, B: 2, C: 3}


class MarkTests(unittest.TestCase):
    def setUp(self):
        self.t = 100.0
        self.m = {w: mk.Marks(w) for w in (A, B, C)}

    def send(self, who, *to):
        """`who`'s message as the others read it."""
        got = mk.read_marks(self.m[who].out(self.t))
        for w in to or [w for w in self.m if w != who]:
            self.m[w].take(who, got, self.t)

    def kinds(self, who):
        return [m["kind"] for m in self.m[who].state(self.t, NUM)]

    def test_lives(self):
        for kind, (_, secs) in mk.KINDS.items():
            self.setUp()
            self.m[A].add(kind, "Nyx I", AT, self.t)
            self.send(A)
            self.t += secs - 1
            self.m[B].tick(self.t)
            self.assertEqual(self.kinds(B), [kind])
            self.t += 2
            for w in (A, B):
                self.m[w].tick(self.t)
                self.assertEqual(self.kinds(w), [], kind)

    def test_the_oldest_goes_first_and_one_place_to_meet(self):
        for i in range(7):
            self.m[A].add("loot", "Nyx I", AT, self.t + i)
        self.assertEqual(sorted(self.m[A].own), [3, 4, 5, 6, 7])
        self.m[A].add("group", "Nyx I", AT, self.t)
        self.m[A].add("group", "Nyx I", AT, self.t)
        self.assertEqual([m["kind"] for m in self.m[A].own.values()].count("group"), 1)

    def test_undo(self):
        ref = self.m[A].add("enemy", "Nyx I", AT, self.t)
        self.send(A)
        self.assertFalse(self.m[B].drop(ref))           # only your own
        self.assertTrue(self.m[A].drop(ref))
        self.assertFalse(self.m[A].drop(ref))
        self.send(A)
        self.assertEqual(self.kinds(B), [])

    def test_anyone_can_say_taken(self):
        ref = self.m[A].add("weapon", "Nyx I", AT, self.t)
        self.send(A)
        late = mk.read_marks(self.m[A].out(self.t))
        self.assertTrue(self.m[B].answer(ref, "taken", self.t))
        self.send(B)
        for w in (A, B, C):
            self.assertEqual(self.kinds(w), [], w)
        self.m[C].take(A, late, self.t)                 # the sender hadn't heard of it yet
        self.assertEqual(self.kinds(C), [])

    def test_a_taken_find_is_repeated_until_its_sender_knows(self):
        ref = self.m[A].add("ammo", "Nyx I", AT, self.t)
        self.send(A)
        self.m[B].answer(ref, "taken", self.t)
        for _ in range(3):                              # A is there but misses B's messages
            self.t += 20
            self.send(A)
            self.assertIn("r", self.m[B].out(self.t))
        self.send(B)
        for _ in range(2):
            self.t += 20
            self.send(A)
            self.m[B].tick(self.t)
        self.assertNotIn("r", self.m[B].out(self.t))

    def test_answers_fit_the_kind(self):
        order, find = self.m[A].add("go", "Nyx I", AT, self.t), self.m[A].add("loot", "Nyx I", AT, self.t)
        self.send(A)
        self.assertFalse(self.m[B].answer(order, "taken", self.t))
        self.assertFalse(self.m[B].answer(find, "yes", self.t))
        self.assertFalse(self.m[B].answer("cccccc:9", "yes", self.t))
        self.assertTrue(self.m[B].answer(order, "no", self.t))
        self.m[C].said[B] = {order: "taken"}
        self.m[C].take(B, {"marks": [], "answers": {order: "taken"}}, self.t)       # a forged one doesn't end an order
        self.assertIn("go", self.kinds(C))

    def test_who_an_order_is_for(self):
        self.m[A].add("go", "Nyx I", AT, self.t, B)
        self.m[A].add("watch", "Nyx I", AT, self.t)
        self.send(A)
        self.assertEqual({m["kind"]: (m["to"], m["forYou"]) for m in self.m[B].state(self.t, NUM)}, {"go": (0, True), "watch": (None, True)})
        self.assertEqual({m["kind"]: (m["to"], m["forYou"]) for m in self.m[C].state(self.t, NUM)}, {"go": (2, False), "watch": (None, True)})

    def test_there(self):
        self.m[A].add("go", "Nyx I", AT, self.t)
        self.send(A)
        k = 1.004                                       # 4 km up over the same spot
        self.m[B].tick(self.t, "Nyx I", [v * k for v in AT])
        self.assertTrue(self.m[B].state(self.t, NUM)[0]["forYou"])
        self.m[B].tick(self.t, "microTech", (.005, 600.0, 800.0))
        self.assertTrue(self.m[B].state(self.t, NUM)[0]["forYou"])
        self.m[B].tick(self.t, "Nyx I", (.005, 600.0, 800.0))
        self.assertEqual(self.m[B].state(self.t, NUM)[0]["you"], "there")

    def test_there_on_a_slope(self):
        """Outside, the plan's height is the nearest piece of the site, a few metres off."""
        up = [v * 1.000009 for v in AT]                 # 9 m above it
        for rough, there in ((False, None), (True, "there")):
            self.setUp()
            self.m[A].add("go", "Nyx I", AT, self.t, rough=rough)
            self.send(A)
            self.m[B].tick(self.t, "Nyx I", up)
            self.assertEqual(self.m[B].state(self.t, NUM)[0]["you"], there)
        self.m[B].mine.clear()
        self.m[B].tick(self.t, "Nyx I", [v * 1.00005 for v in AT])          # 50 m above: flying over is not there
        self.assertIsNone(self.m[B].state(self.t, NUM)[0]["you"])

    def test_finds_stay_when_their_finder_leaves(self):
        self.m[A].add("med", "Nyx I", AT, self.t)
        self.m[A].add("go", "Nyx I", AT, self.t)
        self.send(A)
        self.m[B].left(A)
        self.assertEqual(self.kinds(B), ["med"])
        self.assertIsNone(self.m[B].state(self.t, {C: 3})[0]["by"])

    def test_odd_entries(self):
        good = self.m[A]
        good.add("go", "Nyx I", AT, self.t, B, "<b>go!</b>")
        q = good.out(self.t)
        self.assertEqual(mk.read_marks(q)["marks"][0]["note"], "bgo!b")
        row = q["k"][0]
        for i, bad in ((0, 0), (0, "1"), (1, "z"), (1, ["g"]), (2, 10 ** 9), (2, 1.5), (3, True), (5, -1), (6, "bbbbb"), (6, None), (7, 2), (7, "1")):
            self.assertEqual(mk.read_marks(dict(q, k=[row[:i] + [bad] + row[i + 1:]]))["marks"], [], (i, bad))
        self.assertEqual(len(mk.read_marks(dict(q, k=[["x"], row]))["marks"]), 1)       # a kind of a later CSR is skipped alone
        self.assertEqual(len(mk.read_marks(dict(q, k=[row] * 50))["marks"]), mk.MARKS_MAX)
        for bad in (dict(q, kb="Earth"), dict(q, k="x"), {}, dict(q, kb=5)):
            self.assertEqual(mk.read_marks(bad)["marks"], [])
        for bad in ([["aaaaaa:1", "x"]], [["aaaaaa", "y"]], [[1, 2]], "x", [["aaaaaa:1"]], [["aaaaaa:1", []]]):
            self.assertEqual(mk.read_marks({"r": bad})["answers"], {})


if __name__ == "__main__":
    unittest.main()
