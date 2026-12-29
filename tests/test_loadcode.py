"""A loadout code: what goes in comes out, and nothing a stranger puts in it gets further than it should."""
import base64
import json
import os
import random
import struct
import sys
import unittest
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT]
import sc_loadcode as C  # noqa: E402
import sc_loadouts  # noqa: E402

with open(os.path.join(ROOT, "sc_specs.json"), encoding="utf-8") as _fh:
    SPECS = json.load(_fh)
ONE = {"kind": "ship", "of": "aegs_gladius", "name": "Night Hunter", "game": "5.0.205-LIVE.13486822", "look": {"paint": "Paint_Gladius_Black_Grey_Grey_Geometric"},
       "items": {"hardpoint_gun_nose/hardpoint_class_2": {"c": "behr_lasercannon_s3"}, "hardpoint_gun_left_wing/hardpoint_class_2": {"c": "behr_lasercannon_s3"},
                 "hardpoint_missilerack_left_wing_inner": {"c": ""}}}


def pack(o, head="CSR1-"):
    """A code with anything in it."""
    raw = o if isinstance(o, bytes) else json.dumps(o).encode()
    z = zlib.compressobj(9, zlib.DEFLATED, -15, 9, zlib.Z_DEFAULT_STRATEGY, C.WORDS)
    b = z.compress(raw) + z.flush()
    return head + base64.urlsafe_b64encode(struct.pack(">I", zlib.crc32(b)) + b).decode().rstrip("=")


class There(unittest.TestCase):
    def test_a_ship_comes_back_whole(self):
        d, out = C.read(C.write(ONE), SPECS, lambda s: ["Paint_Gladius_Black_Grey_Grey_Geometric"])
        self.assertEqual((d, out), ({k: ONE[k] for k in ("kind", "of", "name", "game", "items", "look")}, []))

    def test_it_is_short(self):
        self.assertLess(len(C.write(ONE)), 230)

    def test_line_breaks_of_a_chat_do_no_harm(self):
        c = C.write(ONE)
        self.assertEqual(C.unpack(" " + c[:40] + "\n" + c[40:] + "\r\n"), C.unpack(c))

    def test_gear(self):
        d, out = C.read(C.write({"kind": "person", "of": "", "name": "Bunker", "items": {"p": {"c": "behr_rifle_ballistic_01"}, "p/o": {"c": ""}}}), SPECS)
        self.assertEqual((d["kind"], d["items"], out), ("person", {"p": {"c": "behr_rifle_ballistic_01"}, "p/o": {"c": ""}}, []))

    def test_every_ship_with_everything_changed_fits(self):
        for k, s in SPECS["ships"].items():
            d = {"kind": "ship", "of": k, "name": "x", "game": SPECS["version"], "items": {p[0]: {"c": random.Random(p[0]).choice(list(SPECS["of"]))} for p in s["load"] if p[0] not in [m[0] for m in s.get("mods", ())]}}
            c = C.write(d)
            self.assertLessEqual(len(c), C.LONG, k)
            self.assertEqual(C.read(c, SPECS)[0]["items"], d["items"], k)

    def test_the_store_takes_what_comes_out(self):
        d, _ = C.read(C.write(ONE), SPECS)
        self.assertEqual(sc_loadouts.one(dict(d, id="abc123", changed=1))["items"], ONE["items"])

    def test_the_words_never_change(self):
        """Every code ever given away needs the same bytes."""
        self.assertEqual(zlib.crc32(C.WORDS), CRC_OF_WORDS)
        self.assertEqual(C.unpack(OLD)["items"], {k: v["c"] for k, v in ONE["items"].items()})


class Left(unittest.TestCase):
    """What a code may name that isn't here."""
    def test_unknown_part_and_slot(self):
        d, out = C.read(pack({"o": "aegs_gladius", "i": {"new_gun_s3": ["hardpoint_gun_nose/hardpoint_class_2"], "behr_lasercannon_s3": ["hardpoint_nowhere"]}}), SPECS)
        self.assertEqual((d["items"], sorted(out)), ({}, [["hardpoint_gun_nose/hardpoint_class_2", "new_gun_s3"], ["hardpoint_nowhere", "behr_lasercannon_s3"]]))

    def test_missiles_of_a_rack_the_code_brings(self):
        r, m = "hardpoint_missilerack_left_wing_outer", "misl_s01_ir_beha_pioneer"
        rack = next(k for k, v in SPECS["racks"].items() if len(v) > 2 and k.startswith("mrck_s03"))
        slot = r + "/" + SPECS["racks"][rack][2][0]
        m = next(k for k in SPECS["of"] if k.startswith("misl_s01"))
        self.assertIn(slot, C.read(pack({"o": "aegs_gladius", "i": {rack: [r], m: [slot]}}), SPECS)[0]["items"])
        self.assertEqual(C.read(pack({"o": "aegs_gladius", "i": {rack: [r], m: [r + "/no_such_place"]}}), SPECS)[1], [[r + "/no_such_place", m]])

    def test_modules_and_what_they_bring(self):
        m, r = "hardpoint_module", "hardpoint_module/missile_01_rack"
        items = {m: {"c": "rsi_aurora_mk2_module_missile"}, r + "/missile_01_attach": {"c": ""}, "hardpoint_module/hardpoint_shield_generator_back": {"c": "shld_godi_s01_allstop_scitem"}}
        d, out = C.read(C.write({"of": "rsi_aurora_mk2", "name": "DM", "items": items}), SPECS)
        self.assertEqual((d["items"], out), (items, []))
        d, out = C.read(C.write({"of": "rsi_aurora_mk2", "items": {k: v for k, v in items.items() if k != m}}), SPECS)
        self.assertEqual((d["items"], len(out)), ({}, 2))                         # without the module there is no such slot

    def test_a_module_slot_takes_only_its_modules(self):
        def left(of, slot, c):
            return C.read(C.write({"of": of, "items": {slot: {"c": c}}}), SPECS)[1]
        self.assertEqual(left("glsn_shiv", "hardpoint_front", "grey_shiv_cosmetic_front_b"), [])
        self.assertTrue(left("glsn_shiv", "hardpoint_front", "grey_shiv_cosmetic_back_b"))
        self.assertTrue(left("glsn_shiv", "hardpoint_front", "klwe_laserrepeater_s3"))
        self.assertEqual((left("argo_mpuv_base", "hardpoint_module", ""), left("rsi_galaxy", "hardpoint_module", "")), ([], [["hardpoint_module", ""]]))

    def test_torpedoes_of_a_module(self):
        items = {"hardpoint_front_module": {"c": "aegs_retaliator_module_front_bomber"}, "hardpoint_front_module/hardpoint_torpedo_launcher_fore/missile_01_attach": {"c": next(k for k in SPECS["of"] if k.startswith("misl_s09"))}}
        self.assertEqual(C.read(C.write({"of": "aegs_retaliator", "items": items}), SPECS)[1], [])

    def test_a_replaced_turret_has_no_slots_left(self):
        gun = {"hardpoint_weapon_center/hardpoint_weapon_left/hardpoint_class_2": {"c": "behr_lasercannon_s3"}}
        self.assertEqual(C.read(C.write({"of": "anvl_hornet_f7cm_mk2", "items": gun}), SPECS)[1], [])
        self.assertEqual(len(C.read(C.write({"of": "anvl_hornet_f7cm_mk2", "items": dict(gun, hardpoint_weapon_center={"c": "umnt_anvl_s5_cap_mk2"})}), SPECS)[1]), 1)

    def test_paint_the_ship_has_not(self):
        d, out = C.read(C.write(ONE), SPECS, lambda s: ["Default"])
        self.assertEqual((d["look"], out), ({}, [["paint", ONE["look"]["paint"]]]))

    def test_renamed_ship(self):
        old = next(iter(SPECS["also"]))
        self.assertEqual(C.read(pack({"o": old}), SPECS)[0]["of"], SPECS["also"][old])


class Stranger(unittest.TestCase):
    def bad(self, text, says="damaged"):
        with self.assertRaises(C.Bad) as e:
            C.read(text, SPECS)
        self.assertIn(says, str(e.exception))

    def test_not_a_code(self):
        for t in ("", "hello", None, 5, [], "CSR-", "{}", "https://example.com/CSR", "x" * 10 ** 6):
            self.bad(t, "not a CSR")

    def test_newer(self):
        self.bad(C.write(ONE).replace("CSR1-", "CSR2-"), "newer version")

    def test_every_wrong_letter_is_noticed(self):
        c = C.write(ONE)
        for i in range(5, len(c)):
            self.bad(c[:i] + ("A" if c[i] != "A" else "B") + c[i + 1:])

    def test_cut_off(self):
        c = C.write(ONE)
        for i in range(6, len(c), 3):
            self.bad(c[:i])

    def test_a_bomb_does_not_unpack(self):
        self.bad(pack(b'{"n":"' + b"a" * 5_000_000 + b'"}'))
        self.bad(pack(b"[" * 30000 + b"]" * 9000))

    def test_wrong_shapes(self):
        for o in ([], 5, None, {"i": []}, {"i": {"a b": ["x"]}}, {"i": {"a": "x"}}, {"i": {"a": [1]}}, {"i": {"a": ["<b>"]}}, {"o": 5}, {"o": "../x"}, {"o": ["a"]}, {"n": {}}, {"i": {"a": [f"s{i}" for i in range(C.SLOTS + 1)]}}):
            self.bad(pack(o))

    def test_unknown_ship(self):
        self.bad(pack({"o": "aegs_nothing"}), "not in your Catalog")

    def test_name_and_version_are_plain(self):
        d = C.unpack(pack({"n": "a\u202e\n<b>\x00" + "x" * 500, "g": "<script>", "p": "a b"}))
        self.assertEqual((d["name"][:5], len(d["name"]), d["game"], d["paint"]), ("a <b>", 60, "", ""))

    def test_random_bytes(self):
        r = random.Random(1)
        for _ in range(500):
            b = r.randbytes(r.randrange(1, 200))
            self.bad("CSR1-" + base64.urlsafe_b64encode(struct.pack(">I", zlib.crc32(b)) + b).decode().rstrip("="))


CRC_OF_WORDS = 2758828954
OLD = "CSR1-CuCMRKsGZxFwVkjPSUzJLC2GJnI_UDAoeJTmAY3AluANjU0szCyMjFASvjvEiHinHFA6cC9KrYQSqfm5qSVFmcmwnIHpGmPUzAKKXUQ6IjslACMN1Vys6TQ-Mw-Y45Ria2sB"


class Api(unittest.TestCase):
    def test_a_code_there_and_back(self):
        import sc_stats
        L = {"id": "abcdef12", "name": "Mine", "kind": "ship", "of": "orig_m80", "game": "5.0.205-LIVE.1", "changed": 1, "items": {"hardpoint_weapon_frontleft/hardpoint_class_2": {"c": "behr_lasercannon_s5"}}, "look": {"paint": "Paint_M80_teal_black_green"}}
        r = sc_stats.loadouts_act({"do": "code", "loadout": L})
        got = sc_stats.loadouts_act({"do": "read", "text": r["code"]})
        self.assertTrue(got["ok"])
        self.assertEqual([got["loadout"][k] for k in ("of", "items", "look", "game")], [L[k] for k in ("of", "items", "look", "game")])
        self.assertEqual(got["out"], [])

    def test_bad_questions(self):
        import sc_stats
        for b in ({"do": "read"}, {"do": "read", "text": 5}, {"do": "read", "text": "CSR1-AAAA"}, {"do": "code"}, {"do": "code", "loadout": {"id": 1}}, [], None, "x"):
            r = sc_stats.loadouts_act(b)
            self.assertFalse(r["ok"])
            self.assertTrue(r["error"])


if __name__ == "__main__":
    unittest.main()
