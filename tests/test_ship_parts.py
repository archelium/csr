"""Real loadouts out of the logs: the reader, numbers to slots, the ships' names, and the page's rules in Node."""
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests"), os.path.join(ROOT, "tools")]
import build_spawn  # noqa: E402
import sc_csr_items  # noqa: E402
import sc_csr_shiplog  # noqa: E402
import sc_loadouts  # noqa: E402
import sc_ship_parts as P  # noqa: E402
import sc_stats  # noqa: E402

SPECS = sc_csr_items.SPECS.d
N = 1026347675702
UTC = "2026-12-25T08:51:20"


def feed(*lines):
    log = P.PartsLog()
    for x in lines:
        x = f"<{UTC}.848Z> {x}"
        if any(k in x for k in P.MARKS):
            log.feed(x, UTC)
    return log.result()


def save(ship, *items):
    return [f"[Notice] <Loadout Save Entries> The loadout save of entity {ship} in inventory 1:Location:2 has 1 attach entries and 1 detach entries from the editor: [T]"] + [
        f"   {'Attach' if s == '+' else 'Detach'} EntityId[{i}], EntityClass[{c}], Parent[{p}], Port[{port}], PortCrc[1]" for s, c, i, p, port in items]


def out(n):
    return f"[Notice] <CEntityComponentShipListProvider::SetVehicleSpawningInformations> SetVehicleSpawningInformations - VehicleEntityId: [{n}], LandingArea: x"


def seat(cls, n):
    return f"[Notice] <Vehicle Control Flow> x: Local client node [1] granted control token for '{cls}_{n}' [{n}]"


def lost(cls, n):
    return f"[Error] <CAttachableComponent::GetPortFromId> Attachment [{n} ({cls}_{n} - Class({cls}) - Context(x))] failed to find requested Port with ID 0 because Entity [1 (NULL)] does not exist"


def read(*logs, rec=()):
    return P.Ships(SPECS).read([{"parts": x} for x in logs], rec)


def off(ship, path, extra=1):
    """The number of a stock part: its place, plus what the player brought along before it."""
    return next(i for i, (p, _) in enumerate(P.spawn()[ship]) if p.lower() == path.lower()) + 1 + extra


class Log(unittest.TestCase):
    def test_a_save(self):
        got = feed(out(N), seat("DRAK_Dragonfly_Pink", N), *save(N, ("-", "APAR_BallisticScatterGun_S1", N + 34, N + 33, "hardpoint_class_2"), ("+", "KLWE_LaserRepeater_S1", 989607094039, N + 33, "hardpoint_class_2")))
        self.assertEqual((got["own"], got["cls"], len(got["saves"][0][2])), ([N], {str(N): "DRAK_Dragonfly_Pink"}, 2))
        json.dumps(got)

    def test_nothing(self):
        self.assertIsNone(feed("[Notice] <Something> EntityId"))
        self.assertIsNone(feed(seat("DRAK_Dragonfly_Pink", N)))              # a seat alone may be somebody else's ship

    def test_what_the_game_writes_twice_counts_once(self):
        x = save(N, ("+", "Paint_A", 5, N, "hardpoint_paint")) + [f"[Notice] <Loadout Save Port Occupancy> The entity graph query for the loadout save of entity {N} returned 63 entities.", f"   Attach EntityId[5], Parent[{N}], Port[hardpoint_paint], PortCrc[1]"]
        self.assertEqual(len(feed(*x)["saves"][0][2]), 1)

    def test_kept_with_the_session(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "Game.log")
            with open(f, "w", encoding="utf-8") as fh:
                fh.write("\n".join(f"<{UTC}.848Z> {x}" for x in [out(N), *save(N, ("+", "KLWE_LaserRepeater_S1", 7, N + 33, "hardpoint_class_2"))]))
            s = sc_stats.scan_log(f)
        self.assertEqual(s["parts"]["own"], [N])
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "Game.log")
            open(f, "w").close()
            self.assertNotIn("parts", sc_stats.scan_log(f))


class Slots(unittest.TestCase):
    def test_the_checksum_is_the_logs(self):
        for name, crc in {"hardpoint_radar": 4242621983, "hardpoint_paint": 1322614003, "hardpoint_class_2": 1526320612, "hardpoint_cooler_left": 2657372718}.items():
            self.assertEqual(build_spawn.crc32c(name), crc)

    def test_the_order_of_a_real_ship(self):
        """The M60 of 21 December 2026, numbers from the log."""
        real = {"hardpoint_cooler_right": 39, "hardpoint_cooler_left": 51, "hardpoint_quantum_drive": 52, "hardpoint_quantum_drive/hardpoint_Jump_Drive": 53, "hardpoint_power_plant": 69, "hardpoint_radar": 73}
        self.assertEqual({k: off("orig_m60", k, 2) for k in real}, real)
        self.assertEqual(set(P.spawn()), set(SPECS["ships"]))

    def test_only_a_sure_place_counts(self):
        self.assertEqual(P.place([], [(5, [4])]), [4])
        self.assertEqual(P.place([], [(5, [4, 90])]), [None])
        self.assertEqual(P.place([(3, 2)], [(5, [4, 90])]), [4])
        self.assertEqual(P.place([(3, 2), (60, 50)], [(5, [1, 4, 90])]), [4])               # the others are outside
        self.assertEqual(P.place([], [(4, [3, 88, 90, 135]), (145, [3, 88, 90, 135])]), [3, 135])
        self.assertEqual(P.place([], [(4, [3, 6]), (9, [3, 6])]), [3, 6])                    # as many as places
        self.assertEqual(P.place([], [(4, [3, 6, 9]), (7, [3, 6, 9])]), [None, None])
        self.assertEqual(P.place([], [(9, []), (10, [2])]), [None, 2])
        self.assertEqual(P.rising([(1, 5), (2, 1), (3, 2), (4, 9)]), [(2, 1), (3, 2), (4, 9)])

    def test_a_save_leads_to_the_slot(self):
        z = 1021606725360
        a, b = off("rsi_zeus_es", "hardpoint_gun_right", 5), off("rsi_zeus_es", "hardpoint_gun_left", 18)
        got = read(feed(out(z), seat("RSI_Zeus_ES", z), *save(z, ("-", "Controller_Flight_RSI_Zeus_ES", z + 49, z, "hardpoint_controller_flight"), ("-", "ESPR_BallisticCannon_S4", z + b + 1, z + b, "hardpoint_class_2"), ("-", "ESPR_BallisticCannon_S4", z + a + 1, z + a, "hardpoint_class_2"),
                                                             ("+", "BEHR_LaserCannon_S4", 11, z + b, "hardpoint_class_2"), ("+", "BEHR_LaserCannon_S4", 12, z + a, "hardpoint_class_2"), ("+", "Paint_X", 13, z, "hardpoint_paint"))))[0]
        self.assertEqual({k: v[0] for k, v in got["slots"].items()}, {"hardpoint_gun_left/hardpoint_class_2": "behr_lasercannon_s4", "hardpoint_gun_right/hardpoint_class_2": "behr_lasercannon_s4"})
        self.assertEqual((got["of"], got["paint"][0], got["open"]), ("rsi_zeus_es", "Paint_X", []))

    def test_taken_out_is_empty_and_the_later_one_counts(self):
        first = feed(out(N), seat("ORIG_m60", N), *save(N, ("+", "COOL_AEGS_S01_Glacier_SCItem", 5, N, "hardpoint_cooler_left"), ("+", "RADR_IASI_S01_Name", 6, N, "hardpoint_radar")))
        later = json.loads(json.dumps(feed(out(N), *save(N, ("-", "COOL_AEGS_S01_Glacier_SCItem", 5, N, "hardpoint_cooler_left"))).copy()).replace("08:51:20", "09:51:20"))
        for logs in ((first, later), (later, first)):
            got = read(*logs)[0]
            self.assertEqual((got["slots"]["hardpoint_cooler_left"][0], got["slots"]["hardpoint_radar"][0]), ("", "radr_iasi_s01_name"))

    def test_a_list_from_unloading(self):
        ship = P.spawn()["orig_m80"]
        fixed = [(i, c) for i, (_, c) in enumerate(ship) if sum(x[1] == c for x in ship) == 1 and P.Ships(SPECS).kind(c) not in P.FITTED]
        at = off("orig_m80", "hardpoint_powerplant_right")
        got = read(feed(out(N), seat("ORIG_m80", N), *[lost(c, N + i + 2) for i, c in fixed], lost("POWR_AMRS_S02_JS400_SCItem", N + at), lost("Paint_M80_A", N + 40)))[0]
        self.assertEqual((got["slots"]["hardpoint_powerplant_right"][0], got["slots"]["hardpoint_powerplant_right"][2], got["paint"][0]), ("powr_amrs_s02_js400_scitem", "list", "paint_m80_a"))
        got = read(feed(out(N), seat("ORIG_m80", N), lost("POWR_AMRS_S02_JS400_SCItem", N + 60)))[0]
        self.assertEqual((got["slots"], [o[0] for o in got["open"]]), ({}, ["powr_amrs_s02_js400_scitem"]))        # alone it could be either one

    def test_somebody_elses_ship_stays_out(self):
        self.assertEqual(read(feed(seat("ORIG_m80", N), lost("POWR_AMRS_S02_JS400_SCItem", N + 60))), [])

    def test_guns_of_a_recording(self):
        g = P.Guns()
        a = {"actor.state.seat_name": f"DRAK_Dragonfly_Pink_Seat_{N + 23}", "vehicle.state.class_name": "DRAK_Dragonfly_Pink", "weapons.weapons[0].name": f"KLWE_LaserRepeater_S1_{N + 26}", "weapons.weapons[1].name": f"KLWE_LaserRepeater_S1_{N + 35}"}
        for t in (0, 1, 2):
            g.step(t, a)
        self.assertEqual(g.rows, [])                                # seat and guns come one after the other
        for t in (4, 9):
            g.step(t, a)
        g.step(10, {k: v for k, v in a.items() if "weapons" not in k})
        self.assertEqual(len(g.rows), 1)
        got = read(feed(out(N)), rec=[{"guns": [["2026-12-25T17:23:46", *g.rows[0][1:]]]}])[0]
        self.assertEqual(got["slots"], {f"hardpoint_weapon_{s}/hardpoint_class_2": ["klwe_laserrepeater_s1", "2026-12-25", "guns"] for s in ("left", "right")})
        self.assertEqual(read(rec=[{"guns": [["2026-12-25T17:23:46", *g.rows[0][1:]]]}]), [])        # not known as yours


class Fleet(unittest.TestCase):
    def ship(self, i, nums=(), **o):
        return dict({"id": f"ship000{i}", "acct": "me", "of": "aegs_idris_p", "name": f"I{i}", "loaner": False, "nums": list(nums)}, **o)

    def test_two_of_a_class(self):
        with tempfile.TemporaryDirectory() as d:
            t = iter(range(1, 99))
            s = sc_loadouts.Store(lambda: os.path.join(d, "l.json"), lambda: next(t))
            self.assertNotIn("ships", s.data())
            s.act({"do": "ship", "ship": self.ship(1, [5, 6])})
            got = s.act({"do": "ship", "ship": self.ship(2, [6, "x", -1, True], loaner=True)})
            self.assertEqual({x["id"]: (x["nums"], x["loaner"]) for x in got["ships"]}, {"ship0001": ([5], False), "ship0002": ([6], True)})      # a number has one ship
            s.act({"do": "save", "loadout": {"id": "abc123", "kind": "ship", "of": "aegs_idris_p", "items": {}, "ship": "ship0002", "log": {"at": "x"}}})
            again = sc_loadouts.Store(lambda: os.path.join(d, "l.json")).data()
            self.assertEqual((len(again["ships"]), again["loadouts"][0]["ship"]), (2, "ship0002"))
            self.assertEqual(sc_loadouts.merge(again, {"ships": [self.ship(3, [5], changed=99)]})["ships"][0]["nums"], [5])
            self.assertEqual(len(s.act({"do": "unship", "id": "ship0001"})["ships"]), 1)
            self.assertFalse(s.act({"do": "ship", "ship": self.ship(1, of="")})["ok"])


@unittest.skipUnless(shutil.which("node"), "needs node")
class Page(unittest.TestCase):
    K = "const K=[{n:1,of:'orig_m60',at:'2026-12-21T12',slots:{hardpoint_cooler_left:['cool_aegs_s01_glacier_scitem','2026-12-21','save'],hardpoint_radar:['radr_nave_s01_snsr6','2026-12-21','list']},open:[],paint:null},{n:2,of:'orig_m60',at:'2026-12-25T12',slots:{hardpoint_cooler_left:['','2026-12-25','save'],hardpoint_power_plant:['klwe_laserrepeater_s3','2026-12-25','save']},open:[['radr_nave_s01_snsr6','2026-12-25','guns'],['shld_godi_s01_allstop_scitem','2026-12-25','guns']],paint:['paint_m60_a','2026-12-25']}];"

    def node(self, js):
        import test_csr_loadouts as T
        return T.node(sc_csr_shiplog.SHIPLOG_MODEL_JS.replace("if(typeof module", "if(0&&typeof module") + self.K + js)

    def test_one_ship_has_every_number_and_two_are_asked_for(self):
        got = self.node("const S=[{id:'a',of:'orig_m60',name:'B',nums:[1]},{id:'b',of:'orig_m60',name:'A',nums:[]}], f=s=>{ const g=slShips(K,s,'orig_m60'); return [g.ships.map(x=>[x.ship&&x.ship.name,x.L.map(k=>k.n)]),g.ask.map(k=>k.n)]; }; return [f([]),f(S.slice(0,1)),f(S)];")
        self.assertEqual(got, [[[[None, [1, 2]]], []], [[["B", [1, 2]]], []], [[["A", []], ["B", [1]]], [2]]])

    def test_the_later_one_counts(self):
        got = self.node("const k=slKnown(K); return [k.at,k.slots.hardpoint_cooler_left,k.slots.hardpoint_radar,k.open,slKnown([]),slDay('2026-12-05T1')];")
        self.assertEqual(got, ["2026-12-25", ["", "2026-12-25"], ["radr_nave_s01_snsr6", "2026-12-21"], [["shld_godi_s01_allstop_scitem", 1, "2026-12-25"]], None, "5 Dec 2026"])

    def test_filled_in(self):
        got = self.node("""const L=Object.freeze({...ship('orig_m60',{x:{c:''}}),look:Object.freeze({paint:'Old'})}), N=slFill(D,L,slKnown(K),['Paint_M60_A']), S=loSlots(D,N), m=id=>slMark(N,S.find(s=>s.id===id));
          const C=loPut(D,N,[S.find(s=>s.id==='hardpoint_radar')],'radr_iasi_s01_name'); return [N.items,N.look,N.log.s,N.log.u.map(u=>u.slice(0,2)),m('hardpoint_cooler_left'),m('hardpoint_radar'),m('hardpoint_cooler_right'),slMark(C,loSlots(D,C).find(s=>s.id==='hardpoint_radar')),slMark(L,S[0]),slMark({...N,of:'orig_m80'},S[0]),slMarks(N,S.filter(s=>/cooler/.test(s.id))),L.items,slFill(D,L,slKnown(K),[]).look];""")
        self.assertEqual(got[:4], [{"hardpoint_cooler_left": {"c": ""}, "hardpoint_shield_generator": {"c": "shld_godi_s01_allstop_scitem"}}, {"paint": "Paint_M60_A"},
                                   {"hardpoint_cooler_left": ["", "2026-12-25"], "hardpoint_radar": ["radr_nave_s01_snsr6", "2026-12-21"], "hardpoint_shield_generator": ["shld_godi_s01_allstop_scitem", "2026-12-25"]}, [["klwe_laserrepeater_s3", 1]]])
        self.assertEqual(got[4:], ["2026-12-25", "2026-12-21", "", None, None, None, {"day": "2026-12-25", "none": 1, "n": 2}, {"x": {"c": ""}}, {}])        # a gun is no power plant: unclear

    def test_the_only_place_for_a_part(self):
        got = self.node("const f=(n,s={})=>{ const N=slFill(D,ship('aegs_idris_p'),{at:'2026-12-27',slots:s,open:[['hrst_laserbeam_bespoke',n,'2026-12-27']],paint:null},null); return [N.items,N.log.u.length]; }; return [f(1),f(2),f(1,{hardpoint_nose_railgun:['klwe_massdriver_s10','2026-12-28']})];")
        self.assertEqual(got, [[{"hardpoint_nose_railgun": {"c": "hrst_laserbeam_bespoke"}}, 0], [{}, 1], [{"hardpoint_nose_railgun": {"c": "klwe_massdriver_s10"}}, 1]])

    def test_the_page(self):
        import test_csr_loadouts as T
        got = T.page("LO.known={archie:[{n:1,of:'orig_m60',at:'2026-12-21T12',slots:{hardpoint_radar:['radr_iasi_s01_name','2026-12-21','save']},open:[[EVIL,'2026-12-21','guns']],paint:null}]}; LO.ships=[]; HG.paints.orig_m60={}; LO.cur={id:'aaaaaa',name:'M60',kind:'ship',of:'orig_m60',items:{}}; LO.view='one'; const h=()=>El('#content').innerHTML; loPage(); const a=h(); LO.cur={...slFill(IT.d,LO.cur,slKnown(LO.known.archie),null),ship:'s'}; LO.ships=[{id:'s',acct:'archie',of:'orig_m60',name:EVIL,loaner:true,nums:[]}]; loPage(); const b=h(); LO.cur={...LO.cur,of:'orig_m80'}; HG.paints.orig_m80={}; loPage(); return [a,b,h()];")
        self.assertIn("From Your Game Log", got[0])
        self.assertNotIn("Not Known", got[0])
        for t in ("Not Known, Shown as Stock", "21 Dec", "Slot Unclear", "Loaner", "sl-n"):
            self.assertIn(t, got[1])
        self.assertNotIn("<img src=x", got[1])
        self.assertNotIn("Not Known", got[2])            # another ship


if __name__ == "__main__":
    unittest.main()
