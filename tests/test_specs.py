"""Technical specs of ships, guns, parts, weapons and armor: the builder on small records, the reader's sums, the shipped list."""
import os
import sys
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tools")]
import build_specs as B  # noqa: E402
import sc_specs  # noqa: E402

REAL = sc_specs.Specs(lambda: sc_specs.default_path(HERE))
SHOT = '<SWeaponActionFireSingleParams fireRate="{r}"><launchParams><SProjectileLauncher pelletCount="{p}" damageMultiplier="{m}"/></launchParams></SWeaponActionFireSingleParams>'


def shot(rate=100, pellets=1, mult=1):
    return SHOT.format(r=rate, p=pellets, m=mult)


def modes(xml):
    return B.modes(ET.fromstring(f"<fireActions>{xml}</fireActions>"))


def step(delay, unit, inner, times=1):
    return f'<SWeaponSequenceEntryParams delay="{delay}" unit="{unit}" repetitions="{times}"><weaponAction>{inner}</weaponAction></SWeaponSequenceEntryParams>'


def seq(*steps):
    return f'<SWeaponActionSequenceParams><sequenceEntries>{"".join(steps)}</sequenceEntries></SWeaponActionSequenceParams>'


class Modes(unittest.TestCase):
    def test_single_and_pellets(self):
        self.assertEqual(modes(shot(50, 8)), [{"m": "single", "rpm": 50, "x": 8}])

    def test_damage_multiplier_counts(self):
        self.assertEqual(modes(shot(100, 2, .5)), [{"m": "single", "rpm": 100, "x": 1}])

    def test_barrels_in_turn_are_one_rate(self):
        self.assertEqual(modes(seq(*[step(750, "RPM", shot(750))] * 3)), [{"m": "auto", "rpm": 750, "x": 1}])

    def test_uneven_sequence(self):
        # two quick shots and a second of rest: 2 shots in 1.2 s
        got = modes(seq(step(300, "RPM", shot()), step(1, "Seconds", shot())))
        self.assertEqual(got, [{"m": "auto", "rpm": 100, "x": 1}])

    def test_burst_keeps_its_pause(self):
        x = '<SWeaponActionFireBurstParams fireRate="900" shotCount="3" cooldownTime="0.25"><launchParams><SProjectileLauncher pelletCount="1"/></launchParams></SWeaponActionFireBurstParams>'
        self.assertEqual(modes(x), [{"m": "burst", "rpm": 900, "x": 1, "n": 3, "wait": .25}])

    def test_charge(self):
        x = f'<SWeaponActionFireChargedParams chargeTime="2" cooldownTime="1"><weaponAction>{shot(350)}</weaponAction><maxChargeModifier damageMultiplier="6"/></SWeaponActionFireChargedParams>'
        self.assertEqual(modes(x), [{"m": "charge", "x": 1, "charge": 2, "wait": 1, "full": 6}])

    def test_beam(self):
        x = '<SWeaponActionFireBeamParams fullDamageRange="65" zeroDamageRange="80"><damagePerSecond><DamageInfo DamageEnergy="120" DamagePhysical="0"/></damagePerSecond></SWeaponActionFireBeamParams>'
        self.assertEqual(modes(x), [{"m": "beam", "dps": {"e": 120}, "range": [65, 80]}])

    def test_unknown_mode_has_no_number(self):
        self.assertEqual(modes("<SWeaponActionParallelParams/>"), [])

    def test_barrels_at_once(self):
        self.assertEqual(modes(f"<SWeaponActionParallelParams><weaponActions>{shot(60, 3) * 3}</weaponActions></SWeaponActionParallelParams>"), [{"m": "single", "rpm": 60, "x": 9}])

    def test_burst_or_single_shot_wrapped_in_a_sequence(self):
        x = '<SWeaponActionFireBurstParams fireRate="700" shotCount="3" cooldownTime="0.15"><launchParams><SProjectileLauncher pelletCount="1"/></launchParams></SWeaponActionFireBurstParams>'
        self.assertEqual(modes(seq(step(625, "RPM", x))), [{"m": "burst", "rpm": 700, "x": 1, "n": 3, "wait": .15}])
        self.assertEqual(modes(seq(step(0, "Seconds", shot(60)))), [{"m": "single", "rpm": 60, "x": 1}])

    def test_all_barrels_with_one_pull_have_no_pace(self):
        x = seq(step(1.2, "Seconds", shot(600)), step(0, "Seconds", shot(600))).replace("<SWeaponActionSequenceParams>", '<SWeaponActionSequenceParams mode="Automatically">')
        self.assertEqual(modes(x + shot(40)), [{"m": "single", "rpm": 40, "x": 1}, {"m": "burst", "x": 1, "n": 2}])

    def test_mode_that_takes_over_with_heat(self):
        hot = shot(200).replace("<SProjectileLauncher", '<SProjectileLauncher projectileType="Secondary"')
        x = f"""<fireActions><SWeaponActionDynamicConditionParams><conditionalWeaponActions><SConditionalWeaponAction><condition><SWeaponConditionHeatLevel><comparer mode="GreaterOrEqual" value="0.4"/>
            </SWeaponConditionHeatLevel></condition><weaponAction>{hot}</weaponAction></SConditionalWeaponAction></conditionalWeaponActions><defaultWeaponAction>{shot(385, 8)}</defaultWeaponAction></SWeaponActionDynamicConditionParams></fireActions>"""
        cold = {"m": "single", "rpm": 385, "x": 8}
        self.assertEqual(B.modes(ET.fromstring(x), {"e": 50}), [cold, {"m": "single", "rpm": 200, "x": 1, "dmg": {"e": 50}, "hot": 40}])
        self.assertEqual(B.modes(ET.fromstring(x)), [cold])         # its damage isn't known


class Ammo(unittest.TestCase):
    def test_hit_and_explosion_stay_apart(self):
        a = B.ammo(ET.fromstring("""<A speed="550" lifetime="2"><projectileParams><BulletProjectileParams>
          <detonationParams><P><explosionParams maxRadius="5"><damage><DamageInfo DamagePhysical="0" DamageEnergy="7"/></damage></explosionParams></P></detonationParams>
          <damage><DamageInfo DamagePhysical="12" DamageEnergy="0"/></damage>
          <damageDropParams><B><damageDropMinDistance><DamageInfo DamagePhysical="40" DamageEnergy="0"/></damageDropMinDistance>
          <damageDropPerMeter><DamageInfo DamagePhysical="0.05" DamageEnergy="0"/></damageDropPerMeter>
          <damageDropMinDamage><DamageInfo DamagePhysical="10" DamageEnergy="0"/></damageDropMinDamage></B></damageDropParams>
        </BulletProjectileParams></projectileParams></A>"""))
        self.assertEqual(a, {"dmg": {"p": 12}, "boom": {"e": 7}, "drop": [40, .05, 10], "v": 550, "range": 1100})


class ModuleSlots(unittest.TestCase):
    """Which slots are for modules and what goes in, on small records."""
    @staticmethod
    def slot(flags="$editable", kind="Module", need="", has="", lo=1, hi=3):
        return B.port(ET.fromstring(f'<SItemPortDef Name="m" MinSize="{lo}" MaxSize="{hi}" Flags="{flags}" RequiredPortTags="{need}" PortTags="{has}"><Types><SItemPortDefTypes Type="{kind}"><SubTypes><Enum value="UNDEFINED"/></SubTypes></SItemPortDefTypes></Types></SItemPortDef>'))

    @staticmethod
    def part(name="A", tags="", need="", s=1, kind="Module"):
        return {"type": kind, "sub": "UNDEFINED", "s": s, "tags": B.tags(tags), "need": B.tags(need), "name": name}

    def test_both_kinds_of_files_say_the_same(self):
        v = B.port(ET.fromstring('<ItemPort minSize="1" maxsize="3" flags="$editable" requiredTags="$Fits"><Types><Type type="Module" subtypes="UNDEFINED"/></Types></ItemPort>'))
        self.assertEqual({k: v[k] for k in ("types", "lo", "hi", "flags", "need")}, {k: self.slot(need="$Fits")[k] for k in ("types", "lo", "hi", "flags", "need")})

    def test_tags_count_both_ways(self):
        self.assertTrue(B.fits(self.slot(need="$ship", has="own"), self.part(tags="Ship other", need="$Own")))
        self.assertFalse(B.fits(self.slot(need="ship"), self.part()))
        self.assertFalse(B.fits(self.slot(), self.part(need="own")))
        self.assertFalse(B.fits(self.slot(), self.part(s=4)))
        self.assertFalse(B.fits(self.slot(), self.part(kind="Door")))

    def test_what_a_player_can_swap(self):
        two = {"a": self.part(), "b": self.part("B"), "c": self.part("")}
        self.assertEqual(B.swaps({"m": (self.slot(), "")}, two), [["m", "", ["a", "b"], 1]])
        self.assertEqual(B.swaps({"m": (self.slot("$editable swaponly"), "a")}, two), [["m", "a", ["a", "b"]]])
        self.assertEqual(B.swaps({"m": (self.slot("$editable swaponly"), "")}, two), [])        # never anything in it
        self.assertEqual(B.swaps({"m": (self.slot("$uneditable"), "a")}, two), [])
        self.assertEqual(B.swaps({"m": (self.slot(kind="Door"), "a")}, two), [])
        self.assertEqual(B.swaps({"m": (self.slot(), "")}, {"a": self.part()}), [])             # one part is no choice

    def test_turret_slots(self):
        def slot(kind="Turret", sub="CanardTurret"):
            return B.port(ET.fromstring(f'<SItemPortDef Name="n" MinSize="3" MaxSize="3" Flags="$editable"><Types><SItemPortDefTypes Type="{kind}"><SubTypes><Enum value="{sub}"/></SubTypes></SItemPortDefTypes></Types></SItemPortDef>'))
        nose = {"a": dict(self.part(s=3, kind="Turret"), sub="CanardTurret")}
        self.assertEqual(B.swaps({"n": (slot(), "")}, nose), [["n", "", ["a"], 1]])            # sold without one
        self.assertEqual(B.swaps({"n": (slot(), "a")}, nose), [])
        self.assertEqual(B.swaps({"n": (slot(sub="GunTurret"), "")}, nose), [])

    def test_the_shipped_list(self):
        d, seen = REAL.d, {}
        for c, s in d["ships"].items():
            for slot, stock, fit, *empty in s.get("mods", ()):
                self.assertTrue(set(fit) - {stock}, c)
                self.assertTrue(stock or empty, c)
                for m in fit:
                    self.assertTrue(d["of"][m][1], m)
                    self.assertIn(d["specs"][d["of"][m][0]]["k"], ("module", "mount"))
                    seen[m] = 1
                    for b in d["brings"].get(m, ()):
                        self.assertTrue(not b[1] or b[1] in d["of"], b)
        self.assertEqual(sum(m.startswith("grey_shiv_") for m in seen), 12)
        self.assertEqual({m: REAL.of(m).get("scu") for m in seen if REAL.of(m).get("scu")}, {
            "argo_mpuv_module_1c_cargopod": 4, "argo_mpuv_module_1t_cargogrid": 16, "rsi_aurora_mk2_module_cargo": 6, "aegs_retaliator_module_front_cargo": 36,
            "aegs_retaliator_module_rear_cargo": 36, "rsi_galaxy_module_cargo": 512, "rsi_galaxy_module_medical": 4})
        self.assertFalse([c for c in d["ships"] if c.startswith("glsn_shiv_temp")])               # the kits are no ships


class Agreed(unittest.TestCase):
    TEXT = r"Item Type: Heavy Armor\nDamage Reduction: 40%\nTemp. Rating: -75 / 105 \nRadiation Protection: 52,800 REM\nRadiation Scrub Rate: 145.8 REM/s"

    def test_only_what_the_text_puts_differently_goes(self):
        o = {"k": "armor", "cut": {"p": 40}, "temp": [-75, 105], "rad": 26800, "scrub": 145.8, "kg": 28.5}
        self.assertEqual(B.agreed(o, self.TEXT), {"k": "armor", "cut": {"p": 40}, "temp": [-75, 105], "scrub": 145.8, "kg": 28.5})

    def test_no_text_no_doubt(self):
        self.assertEqual(B.agreed({"rad": 5, "temp": [0, 1]}, "nothing"), {"rad": 5, "temp": [0, 1]})


class Words(unittest.TestCase):
    LOC = {"n": " P4-AR  Rifle", "d": r"Item Type: Shield\nManufacturer: Gorgon Defender\nClass: Military\nGrade: C\n\nText", "p": "<= PLACEHOLDER =>"}

    def at(self, name, desc="d"):
        return B.words(ET.fromstring(f'<C><SAttachableComponentParams><AttachDef><Localization Name="@{name}" Description="@{desc}"/></AttachDef></SAttachableComponentParams></C>'), self.LOC)

    def test_name(self):
        self.assertEqual([self.at(n)[0] for n in ("n", "p", "gone")], ["P4-AR Rifle", "", ""])

    def test_labels(self):
        t = self.at("n")[1]
        self.assertEqual([B.label(t, k) for k in ("Manufacturer", "Class", "Grade", "Size")], ["Gorgon Defender", "Military", "C", ""])


class Variant(unittest.TestCase):
    BASE = """<Vehicle><Parts id="p"><Part name="main" mass="100" id="m"><Parts><Part name="Body" damageMax="50"/><Part name="gun"><ItemPort minSize="1" maxSize="2" id="g"/></Part></Parts></Part></Parts>
      <Modifications><Modification name="Big"><Elems><Elem idRef="m" name="mass" value="130"/><Elem idRef="g" name="maxSize" value="3"/></Elems></Modification>
      <Modification name="Other" patchFile="Modifications/Other"/></Modifications></Vehicle>"""

    def read(self, name, patch=None):
        return B.vehicle(B.variant(ET.fromstring(self.BASE), name, patch))

    def test_plain(self):
        self.assertEqual(self.read(""), ({"kg": 100, "hull": ["Body", 50]}, {"gun": (1, 2, 0)}))

    def test_single_values(self):
        self.assertEqual(self.read("big"), ({"kg": 130, "hull": ["Body", 50]}, {"gun": (1, 3, 0)}))

    def test_whole_block(self):
        new = ET.fromstring('<Modifications><Parts id="p"><Part name="main" mass="7"/></Parts></Modifications>')
        self.assertEqual(self.read("Other", lambda n: new if n == "Modifications/Other" else None), ({"kg": 7, "hull": None}, {}))


class Loadout(unittest.TestCase):
    def test_closed_slots(self):
        self.assertEqual([B.closed(*x) for x in (("editable", ""), ("$uneditable left", ""), ("invisible uneditable", ""), ("", "Wolf_Gun"), (None, None))], [0, 0, 1, 1, 0])

    def test_what_a_rack_takes(self):
        port = '<SItemPortDef Name="%s" MinSize="2" MaxSize="2"><Types><SItemPortDefTypes Type="%s"><SubTypes>%s</SubTypes></SItemPortDefTypes></Types></SItemPortDef>'
        c = ET.fromstring("<c>" + port % ("a", "Missile", '<Enum value="Missile"/>') + port % ("b", "Missile", '<Enum value="Missile"/><Enum value="Torpedo"/>') + port % ("c", "Bomb", '<Enum value="Utility"/>') + "</c>")
        self.assertEqual(B.takes(c), ["", "|Torpedo", "bomb"])

    def test_barrel_ammo(self):
        self.assertEqual([B.rounds(t) for t in ("FPS_Barrel ballistic_attach", "FPS_Barrel ballistic_attach energy_attach", "FPS_Barrel", "")], ["b", "be", "", ""])

    def test_the_id_wins_over_a_left_over_name(self):
        r = B.Records.__new__(B.Records)
        r.by_name, r.by_ref = {"old": "old.xml"}, {"id": "new.xml"}
        self.assertEqual(r.of({"entityClassName": "Old", "entityClassReference": "id"}), "new.xml")
        self.assertEqual(r.of({"entityClassName": "Old", "entityClassReference": "gone"}), "old.xml")


class Sums(unittest.TestCase):
    def setUp(self):
        self.s = sc_specs.Specs(lambda: None)
        self.s._d = {"specs": [
            {"k": "gun", "s": 3, "dmg": {"e": 100}, "v": 1000, "range": 2000, "modes": [{"m": "auto", "rpm": 600, "x": 1}], "em": 5},
            {"k": "gun", "s": 3, "dmg": {"p": 10}, "modes": [{"m": "burst", "rpm": 900, "x": 1, "n": 3, "wait": .25}]},
            {"k": "shield", "s": 1, "hp": 90, "shield": 3000, "regen": 700, "use": 2, "em": 100},
            {"k": "power", "s": 1, "make": 16, "em": 900}, {"k": "cooler", "s": 1, "cool": 34, "use": 3, "ir": 50}],
            "of": {"g": [0, "Gun"], "b": [1], "s": [2], "p": [3], "c": [4]},
            "ships": {"x": {"load": [["a", "g", 3, 3], ["b", "g", 3, 3], ["s1", "s", 1, 1], ["p", "p", 1, 1], ["c", "c", 1, 1], ["empty", "", 2, 2]]}}}

    def test_dps(self):
        self.assertEqual(self.s.dps(self.s.of("G")), 1000)
        self.assertIsNone(self.s.dps(self.s.of("b")))       # a burst with a pause: what the pause adds is not checked in the game

    def test_stock_total(self):
        t = self.s.total("X")
        self.assertEqual((t["dps"], t["volley"], t["shield"], t["regen"], t["make"], t["use"], t["cool"], t["em"], t["ir"]), (2000, 200, 3000, 700, 16, 5, 34, 1010, 50))
        self.assertFalse(t["open"])

    def test_change_and_empty_slot(self):
        self.assertEqual(self.s.total("x", {"a": ""})["dps"], 1000)
        self.assertEqual(self.s.total("x", {"s1": ""})["shield"], 0)

    def test_a_gun_without_a_rate_is_said_so(self):
        t = self.s.total("x", {"a": "b"})
        self.assertEqual((t["dps"], t["open"]), (1000, ["a"]))

    def test_pellets_have_no_total(self):
        self.s._d["specs"][0]["modes"][0]["x"] = 8
        self.assertIsNone(self.s.dps(self.s.of("g")))

    def test_unknown_things(self):
        self.assertIsNone(self.s.of("nope"))
        self.assertIsNone(self.s.total("nope"))
        self.assertIsNone(sc_specs.Specs(lambda: "nope.json").of("g"))


class ArmorMakers(unittest.TestCase):
    N = {"AAA": "Acme Arms", "BBB": "Bolt Works", "NVS": "Navy Surplus"}

    def made(self, *items):
        return B.armor_makers([(c, n, t, r and (r, self.N[r])) for c, n, t, r in items], self.N)

    def test_the_record_counts(self):
        self.assertEqual(self.made(("aaa_core", "Rock Core", "", "BBB"), ("xyz_core", "Sand Core", "", "AAA")), {"aaa_core": "Bolt Works", "xyz_core": "Acme Arms"})

    def test_a_wrong_record(self):
        self.assertEqual(self.made(("aaa_arms", "Rock Arms", "By Acme Arms.", None), ("aaa_core", "Rock Core Red", "", "BBB"))["aaa_core"], "Acme Arms")
        self.assertEqual(self.made(("aaa_core", "Rock Core", "Acme Arms and Bolt Works", "BBB"))["aaa_core"], "Bolt Works")

    def test_without_a_record(self):
        got = self.made(("aaa_core", "Rock Core", "", None), ("old_arms", "Sand Armor Arms Red", "", "BBB"), ("old_core", "Sand Core", "Worn under Acme Arms gear", None), ("old_legs", "Mud Legs", "", None), ("nvs_suit", "Sea Suit", "", None))
        self.assertEqual(got, {"aaa_core": "Acme Arms", "old_arms": "Bolt Works", "old_core": "Bolt Works"})           # nothing is guessed for the last two

    def test_two_makers_in_one_line(self):
        self.assertNotIn("old_core", self.made(("x_arms", "Sand Arms", "", "AAA"), ("x_legs", "Sand Legs", "", "BBB"), ("old_core", "Sand Core", "", None)))


class Real(unittest.TestCase):
    """the shipped list, read off the records of 5.0.205 by hand"""

    def test_guns(self):
        g = REAL.of("KLWE_LaserRepeater_S3")
        self.assertEqual((g["dmg"], g["v"], g["range"], g["cap"], g["regen"], REAL.dps(g)), ({"e": 117.64}, 1480, 1924, 75, 15, 1470.5))
        self.assertEqual(REAL.of("HRST_LaserScatterGun_S3")["modes"][0]["x"], 8)
        d = REAL.of("jokr_distortioncannon_s3")             # a dummy hit, the damage is in the explosion
        self.assertEqual((d.get("dmg"), d["boom"], REAL.dps(d)), (None, {"d": 182.52}, None))
        self.assertEqual(REAL.of("behr_rifle_ballistic_01")["dmg"], {"p": 12})
        self.assertEqual(REAL.of("behr_rifle_ballistic_01")["mag"], 40)

    def test_a_docked_craft_keeps_its_values_to_itself(self):
        for ship, want in {"rsi_constellation_phoenix": (185, 385, 995, 50025), "rsi_constellation_andromeda": (190, 390, 1000, 46368), "drak_caterpillar": (130, 300, 900, 67320), "drak_ironclad": (110, 290, 900, 104040)}.items():
            s = REAL.ship(ship)
            self.assertEqual(tuple(s[k] for k in ("scm", "boost", "max", "armor")), want, ship)
        self.assertEqual([k for k, s in REAL.d["ships"].items() for p in s["load"] if "itemport_vehicle_attach/" in p[0]], [])

    def test_personal_weapons_all_have_damage(self):
        have = {c: REAL.of(c) for c in ("volt_rifle_energy_01", "volt_shotgun_energy_01", "volt_lmg_energy_01", "klwe_smg_energy_01", "none_shotgun_ballistic_01", "none_pistol_ballistic_01", "apar_hmg_ballistic_01")}
        self.assertEqual({c: REAL.shot(x) for c, x in have.items()}, {"volt_rifle_energy_01": 21, "volt_shotgun_energy_01": 46, "volt_lmg_energy_01": 9, "klwe_smg_energy_01": 21, "none_shotgun_ballistic_01": 72, "none_pistol_ballistic_01": 108, "apar_hmg_ballistic_01": 18.5})
        self.assertEqual(have["volt_rifle_energy_01"]["modes"][1], {"m": "beam", "dps": {"e": 210, "d": 50}, "range": [65, 65], "hot": 40})
        k = REAL.of("none_rifle_multi_01")                  # its first mode fires the second kind of shot
        self.assertEqual((REAL.shot(k), round(REAL.dps(k), 1)), (19, 169.4))

    def test_no_stand_in_numbers(self):
        self.assertEqual(sum(REAL.of("bomb_s03_fski_thunderball")["boom"].values()), 27000)
        for c in REAL.d["of"]:
            x = REAL.of(c)
            self.assertGreater((x.get("lock") or [0, 1])[1], 0, c)
            self.assertTrue(any(x.get("temp") or [1]), c)

    def test_gladius(self):
        self.assertEqual([p[2:] for p in REAL.ship("AEGS_Gladius")["load"] if p[0].startswith("hardpoint_gun") and "/" not in p[0]], [[3, 3]] * 3)
        s, t = REAL.ship("AEGS_Gladius"), REAL.total("AEGS_Gladius")
        self.assertEqual((s["scm"], s["boost"], s["max"], s["turn"], s["kg"]), (226, 520, 1193, [77, 55, 200], 48552))
        self.assertEqual((round(t["dps"]), t["shield"], t["make"], t["use"], t["cool"]), (4035, 7414, 16, 18, 68))     # 18 segments, the quantum drive counts in another unit

    def test_armor_and_its_backpacks(self):
        a = REAL.of("cds_legacy_armor_heavy_core_01_01_01")
        self.assertEqual((a["k"], a["slot"], a["cut"]["p"], a["temp"]), ("armor", "core", 40, [-75, 105]))
        self.assertTrue(REAL.of("clda_utility_heavy_backpack_01_01_01")["cores"])

    def test_renamed_ships_are_there(self):
        d = REAL.d
        for c in ("aegs_hammerhead", "rsi_constellation_andromeda", "rsi_aurora_mr", "crus_c1_spirit", "anvl_carrack", "anvl_paladin", "misc_starlancer_max"):
            self.assertGreater(len(d["ships"][c]["load"]), 5, c)
        self.assertEqual(d["also"]["rsi_aurora_gs_mr"], "rsi_aurora_mr")
        self.assertTrue(all(v in d["ships"] and k not in d["ships"] for k, v in d["also"].items()))

    def test_unfinished_parts_are_not_listed(self):
        shown = {r[0] for r in sc_specs.catalog(REAL)}
        for c in ("radr_default", "cool_iasi_s01_name", "powr_s01_iasi_namea_scitem", "powr_rsi_s04_bengal_scitem", "vncl_gen2_tachyonbeam_s10"):
            self.assertIsNotNone(REAL.of(c), c)
            self.assertNotIn(c, shown)

    def test_what_a_player_can_mount_is_listed(self):
        """Every choice of a slot, and what an own ship comes with unless it is made for that ship alone."""
        rows = sc_specs.catalog(REAL)
        shown, names = {c for r in rows for c in [r[0]] + [s[0] for s in r[6]]}, {n for r in rows for n in [r[1]] + [s[1] for s in r[6]]}
        nobody = {"vncl_mauler"}
        choice = {c for s in REAL.d["ships"].values() for p in s["load"] if len(p) > 6 for c in p[6] or ()}
        self.assertLessEqual({"hrst_laserbeam_bespoke", "klwe_massdriver_s10", "mrck_s10_aegs_idris_nose_s12_torpedo"}, choice)
        self.assertEqual(sorted(choice - shown), [])
        lost = set()
        for ship, s in REAL.d["ships"].items():
            for p in s["load"] if ship not in nobody else ():
                x, r = REAL.of(p[1]), REAL.d["of"].get(p[1])
                if x and x["k"] != "mount" and not x.get("own") and r and len(r) > 1 and r[1] and p[1] not in shown and r[1] not in names:
                    lost.add(p[1])
        self.assertEqual(lost, {"radr_default", "radr_s02_fake"})         # stand-ins without a name of their own, "Radar"

    def test_the_atls(self):
        """A suit that walks: a record of its own kind, no flight data."""
        d = REAL.d
        guns = lambda c: [p[1] for p in d["ships"][c]["load"] if "Weapon" in p[0]]
        self.assertEqual({c: guns(c) for c in ("argo_atls", "argo_atls_geo", "argo_atls_ikti", "argo_atls_geo_ikti_ntls")},
                         {"argo_atls": ["argo_atls_tractorbeam_s1"], "argo_atls_geo": ["mining_laser_shin_klein_s0"], "argo_atls_ikti": ["klwe_laserrepeater_s1_atls"] * 2,
                          "argo_atls_geo_ikti_ntls": ["klwe_laserrepeater_s1_atls_ntls"] * 2})
        self.assertEqual((d["ships"]["argo_atls"]["walk"], "scm" in d["ships"]["argo_atls"]), ([1.99, 2.88], False))
        self.assertEqual([e[1] for e in d["editions"]["argo_atls_geo"]], ["Standard", "Wikelo, Cool Metal", "Wikelo, Orange Line", "Wikelo, Snowland"])
        self.assertTrue(all(REAL.of(c)["own"] for c in ("argo_atls_tractorbeam_s1", "klwe_laserrepeater_s1_atls")))       # no other ship takes them

    def test_nothing_from_a_carrier_among_the_guns(self):
        """The Bengal's cannon says size 5. No gun of a size is far above the rest."""
        by = {}
        for r in sc_specs.catalog(REAL):
            x = REAL.d["specs"][r[5]]
            if x["k"] == "gun" and not x.get("own") and REAL.dps(x):
                by.setdefault(x["s"], []).append(REAL.dps(x))
        self.assertEqual([s for s, v in by.items() if len(v) > 2 and max(v) > 2.5 * sorted(v)[len(v) // 2]], [])

    def test_one_row_for_a_name_and_its_looks(self):
        """No two rows of a slot with the same numbers where one name begins with the other."""
        rows = [r for r in sc_specs.catalog(REAL) if REAL.d["specs"][r[5]]["k"] in ("armor", "weapon", "magazine")]
        by, bad = {}, []
        for r in rows:
            by.setdefault(r[5], []).append(sc_specs.plain(r[1]))
        for names in by.values():
            bad += [(a, b) for i, a in enumerate(names) for j, b in enumerate(names) if i != j and (b + " ").startswith(a + " ")]
        self.assertEqual(bad, [])
        warden = [r for r in rows if r[1].startswith("Warden Backpack")]
        self.assertEqual([(r[0], r[1]) for r in warden], [("vgl_backpack_heavy_01_01_01", "Warden Backpack")])
        self.assertIn(["vgl_combat_heavy_backpack_01_03_01", "Warden Backpack Keystone"], warden[0][6])

    def test_makers_of_armor(self):
        m = lambda c: (lambda r: REAL.d["makers"][r[2]] if len(r) > 2 and r[2] >= 0 else "")(REAL.d["of"][c])
        self.assertEqual({c: m(c) for c in ("basl_combat_heavy_core_01_04_01", "vgl_backpack_heavy_01_01_01", "qrt_combat_medium_backpack_02_01_01", "clda_env_heavy_backpack_01_02_01", "srvl_combat_medium_arms_01_01_01")},
                         {"basl_combat_heavy_core_01_04_01": "Basilisk", "vgl_backpack_heavy_01_01_01": "Virgil", "qrt_combat_medium_backpack_02_01_01": "Quirinus Tech",
                          "clda_env_heavy_backpack_01_02_01": "Caldera", "srvl_combat_medium_arms_01_01_01": ""})
        armor = [c for c, r in REAL.d["of"].items() if REAL.d["specs"][r[0]]["k"] == "armor"]
        self.assertGreater(sum(m(c) != "" for c in armor) / len(armor), .9)

    def test_no_weapon_of_a_creature(self):
        self.assertEqual([r[0] for r in sc_specs.catalog(REAL) if r[0].startswith("vlk_") or any(s[0].startswith("vlk_") for s in r[6])], [])
        self.assertEqual([r[0] for r in sc_specs.catalog(REAL) if r[1] == "BR-2 Shotgun"], ["behr_shotgun_ballistic_01"])

    def test_no_piece_of_armor_is_lost_or_there_twice(self):
        got = [c for r in sc_specs.catalog(REAL) for c in [r[0]] + [s[0] for s in r[6]] if REAL.of(c)["k"] == "armor"]
        self.assertEqual(len(got), len(set(got)))
        self.assertEqual(set(got), {c for c, r in REAL.d["of"].items() if len(r) > 1 and REAL.of(c)["k"] == "armor" and not sc_specs.HIDDEN.search(c)})

    def test_other_numbers_stay_apart(self):
        x = {"k": "armor", "slot": "core"}
        rows = lambda *q: sc_specs.catalog(mock.Mock(d={"specs": [x, dict(x, hp=1), {"k": "cooler"}], "of": {c: [n, name] for c, n, name in q}}))
        names = lambda R: sorted((r[1], [s[1] for s in r[6]]) for r in R)
        self.assertEqual(names(rows(("b_core_02_01", 0, "Core X"), ("a_01_01", 0, "Core X Red"))), [("Core X", ["Core X Red"])])
        self.assertEqual(len(rows(("b_core_02_01", 0, "Core X"), ("a_01_01", 1, "Core X Red"))), 2)
        self.assertEqual(len(rows(("b_core_02_01", 0, "Core X"), ("a_01_01", 0, "Core Xtra"))), 2)      # whole words only
        self.assertEqual(len(rows(("cool_a", 2, "Snow"), ("cool_b", 2, "Snow Pack"))), 2)               # two parts of a ship

    def test_every_loadout_part_is_known(self):
        bad = [(c, p[1]) for c, s in REAL.d["ships"].items() for p in s["load"] if p[1] and not REAL.of(p[1])]
        self.assertEqual(bad, [])

    def test_stock_parts_fit_their_slots(self):
        bad = [(c, p[0], p[1]) for c, s in REAL.d["ships"].items() for p in s["load"] if p[1] and p[3] and len(p) < 5 and not p[2] <= REAL.of(p[1])["s"] <= p[3]]
        self.assertLess(len(bad), 25, bad[:30])             # a few bespoke guns sit in slots of another size

    def test_nothing_made_up(self):
        for n, x in enumerate(REAL.d["specs"]):
            self.assertIn(x["k"], sc_specs.KINDS)
            for k, v in x.items():
                self.assertFalse(v is None or v == {} or v == [], (n, k))

    def test_size(self):
        self.assertLess(os.path.getsize(sc_specs.default_path(HERE)), 1_500_000)

    def test_attachments_with_a_model_of_their_own_have_a_row(self):
        """The Tracers and the FieldLites have the same numbers, but each color is another model."""
        rows = {r[0]: r for r in sc_specs.catalog(REAL) if "_ubarrel_" in r[0]}
        for cls, name in (("klwe_ubarrel_lasr_s1", "Tracer Laser Pointer Orange"), ("klwe_ubarrel_lasr_s1_02", "Tracer Laser Pointer Green"),
                          ("nvtc_ubarrel_lasr_s1", "250-E Laser Pointer"), ("nvtc_ubarrel_flsh_s1_02", "FieldLite Flashlight Blue"),
                          ("nvtc_ubarrel_flsh_s1_03", "FieldLite Flashlight Yellow"), ("nvtc_ubarrel_flsh_s1_04", "FieldLite Flashlight Red")):
            self.assertEqual((rows[cls][1], rows[cls][6]), (name, []))
        self.assertEqual([n for _, n in rows["nvtc_ubarrel_flsh_s1"][6]], ['FieldLite "Scorched" Flashlight'])      # the same model in another color
        self.assertLessEqual(set(sc_specs.OWN_ROW), set(REAL.d["of"]))

    def test_a_body_and_a_name_of_its_own_make_a_row(self):
        rows = {r[0]: r for r in sc_specs.catalog(REAL)}
        for cls, name in (("banu_melee_01", "Njakte Knife"), ("banu_melee_01_red01", "Myuda Knife"), ("banu_melee_01_blue01", "Pambada Knife"), ("banu_melee_01_green01", "Zogo Knife")):
            self.assertEqual((rows[cls][1], rows[cls][6]), (name, []))
        light = rows["rsi_deckcrew_undersuit_01_lum01_01"]
        self.assertEqual([light[1]] + [n for _, n in light[6]], ["One Light Undersuit Red", "One Light Undersuit Teal", "One Light Undersuit Blue"])
        self.assertFalse([n for r in rows.values() if r[1] == "Beacon Undersuit" for _, n in r[6] if "Beacon" not in n])

    def test_a_family_of_armor_is_one_row(self):
        """The same piece, whatever its colors are called and whatever climate a version stands. Only a backpack for other cores is another one."""
        rows = [r for r in sc_specs.catalog(REAL) if REAL.d["specs"][r[5]]["k"] == "armor" and sc_specs.family(r[1])]
        seen = [sc_specs.family(r[1]) for r in rows]
        self.assertEqual({k for k in seen if seen.count(k) > 1 and not k.endswith("Backpack")}, set())
        for name in ("Fortifier Helmet", "FBL-8a Helmet", "Monde Helmet", "Morningstar Helmet", "Morozov-SH Helmet", "Morozov-SH-I Helmet", "Morozov-SH-C Helmet", "Morozov-SH-I Core"):
            self.assertEqual(seen.count(name), 1, name)
        whole = {r[1]: len(r[6]) for r in sc_specs.catalog(REAL)}
        self.assertEqual([n in whole for n in ("Novikov Helmet", 'Novikov "Ascension" Helmet', "Atzkav Sniper Rifle", 'Atzkav "Deadeye" Sniper Rifle', 'Cambio "Heartthrob" SRT')], [True, False, True, False, False])
        self.assertTrue({"OT4-RF (4x Telescopic)", 'OT4-RF "Scorched" (4x Telescopic)', "Njakte Knife", "Zogo Knife"} <= set(whole))      # another zoom, another knife
        for r in rows:                                  # one armor class and one amount of protection in a row, where the game says one
            self.assertEqual({(REAL.of(c)["slot"], REAL.of(c).get("w")) for c in [r[0]] + [s[0] for s in r[6]]}, {(REAL.of(r[0])["slot"], REAL.of(r[0]).get("w"))}, r[1])
        self.assertEqual([sc_specs.family(n) for n in ("Geist Armor Arms Epoque II", "Fieldsbury Dark Bear Helmet Lime", "PH", "Core X")], ["Geist Armor Arms", "Fieldsbury Dark Bear Helmet", "", ""])

    def test_nothing_is_lost_or_twice(self):
        """Every class stands in one row, whichever rows there are. A saved loadout finds its item by the class."""
        seen = [c for r in sc_specs.catalog(REAL) for c in [r[0]] + [s[0] for s in r[6]]]
        self.assertEqual(len(seen), len(set(seen)))
        self.assertLessEqual(set(sc_specs.OWN_ROW), set(seen))


if __name__ == "__main__":
    unittest.main()
