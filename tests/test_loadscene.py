"""The loading page: a random ship that is on this PC, and the numbers of the last scan."""
import os
import random
import tempfile
import unittest

import sc_csr_load
import sc_loadscene as L
import sc_stats


class Store:
    """Pictures by class; two editions share one."""
    PICS = {"aegs_gladius": 0, "drak_corsair": 1, "drak_corsair_gold": 1, "anvl_carrack": 2}

    def __init__(self, folder, here):
        self.dir, self.got = folder, []
        for n in here:
            open(self.path(n), "wb").close()

    def find(self, name, key):
        return self.PICS.get(key) if name == "ship-1600" else None

    def path(self, n):
        return os.path.join(self.dir, f"{n}.bin")

    def get(self, name, key):
        self.got.append(key)
        return b"x"


def data():
    ship = lambda n, h, c="x": {"n": n, "c": c, "h": h}
    acct = lambda h, n, *s: {"career": {"hours": h, "sessions": n}, "csr": {"ships": {"list": list(s)}}}
    return {"default_channel": "LIVE", "ch": {"LIVE": {"primary": "One", "acct": {
        "One": acct(100.4, 7, ship("Corsair", 20), ship("Drake Corsair", 1.5, "DRAK_Corsair"), ship("Gone", 2)), "Two": acct(5, 1)}}}}


NAMES = {"AEGS_Gladius": ("Gladius", "Aegis"), "DRAK_Corsair": ("Corsair", "Drake"), "DRAK_Corsair_Gold": ("Corsair", "Drake"),
         "ANVL_Carrack": ("Carrack", "Anvil"), "XXXX_None": ("", "")}


class Scene(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d, self.rec = d.name, L.record(data(), NAMES)

    def test_only_pictures_on_this_pc(self):
        st = Store(self.d, [1])
        for seed in range(12):
            s = L.scene(self.rec, {}, st, rnd=random.Random(seed))
            self.assertEqual((s["ship"], s["h"], s["n"]), ({"c": "drak_corsair", "n": "Corsair", "h": 21.5}, 100.4, 2))

    def test_not_the_same_ship_twice_in_a_row(self):
        st = Store(self.d, [0, 1])
        for seed in range(12):
            self.assertEqual(L.scene(self.rec, {}, st, "drak_corsair", random.Random(seed))["ship"], {"c": "aegs_gladius", "n": "Gladius", "h": 0})

    def test_the_main_account_counts(self):
        s = L.scene(self.rec, {"LIVE": "Two"}, Store(self.d, [1]))
        self.assertEqual((s["h"], s["n"], s["ship"]["h"]), (5, 0, 0))

    def test_nothing_known_yet(self):
        for rec, st in (({}, None), ({}, Store(self.d, [])), (self.rec, None)):
            self.assertIsNone(L.scene(rec, {}, st)["ship"])
        self.assertEqual(L.scene({}, {}, None), {"ship": None, "h": 0, "n": 0})

    def test_kept_and_read_again(self):
        self.assertEqual(L.load(self.d), {})
        self.assertTrue(L.save(self.d, self.rec))
        self.assertEqual(L.load(self.d), self.rec)
        with open(os.path.join(self.d, L.FILE), "w") as fh:
            fh.write("[broken")
        self.assertEqual(L.load(self.d), {})

    def test_more_pictures_only_when_allowed(self):
        st = Store(self.d, [1])
        L.more(self.rec, st, lambda: False, 0).join(5)
        self.assertEqual(st.got, [])
        L.more(self.rec, st, lambda: True, 0).join(5)
        self.assertEqual(sorted(st.got), ["aegs_gladius", "anvl_carrack"])


class Page(unittest.TestCase):
    def test_every_page_has_the_mark_once(self):
        for h in (sc_stats.BOOT_HTML(), sc_stats.ONBOARD_HTML()):
            self.assertEqual(h.count("const LG="), 1)
            self.assertIn("@font-face", h)
        self.assertNotIn("const LG=", sc_csr_load.TERMINAL_HTML)


if __name__ == "__main__":
    unittest.main()
