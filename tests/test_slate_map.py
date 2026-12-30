"""Kestrel map auto-follow (sc_slate.SLATE_MAP_MODEL_JS) run in Node."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate  # noqa: E402

NODE = shutil.which("node")
BASE = {"sys": "stanton", "place": "", "deep": 0, "qt": "idle", "landed": False, "foot": False, "eva": False,
        "atmo": False, "onBody": False, "surf": True, "local": True}


class _Node(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        with open(os.path.join(cls._td.name, "m.js"), "w", encoding="utf-8") as fh:
            fh.write(sc_slate.SLATE_MAP_MODEL_JS)

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def js(self, expr):
        r = subprocess.run([NODE, "-e", "const M=require('./m.js');process.stdout.write(JSON.stringify(" + expr + "))"],
                           cwd=self._td.name, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)



@unittest.skipUnless(NODE, "node not installed")
class LabelTests(unittest.TestCase):
    def test_a_name_stays_inside_the_map(self):
        """2026-12-30: YOU, PSS Lambda was cut at the edge of the small star map"""
        import re
        import sc_slate
        fn = re.search(r"function labX\(.*", sc_slate.SLATE_JS).group(0)
        js = fn + "\nprocess.stdout.write(JSON.stringify([labX(300,'YOU',true),labX(470,'YOU · PSS Lambda',true),labX(470,'YOU',true),labX(90,'YOU · Levski',false)]))"
        r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
        mid, right, near, left = json.loads(r.stdout or self.fail(r.stderr))
        self.assertEqual((mid, near), (300, 470))
        self.assertLessEqual(right + 16 * 4.6, 516.01)
        self.assertGreaterEqual(left - 12 * 3.5, 83.99)


@unittest.skipUnless(NODE, "node not installed")
class MapFollowTests(_Node):
    def mode(self, **kw):
        return self.js("M.mapWant(%s)" % json.dumps(dict(BASE, **kw)))["mode"]

    def test_open_space_is_system(self):
        self.assertEqual(self.mode(), "sys")

    def test_quantum_is_system(self):
        self.assertEqual(self.mode(deep=2, place="Port Tressler", qt="aligning"), "sys")
        self.assertEqual(self.mode(deep=2, qt="traveling", atmo=True, onBody=True), "sys")

    def test_near_station_or_moon_is_local(self):
        self.assertEqual(self.mode(deep=2, place="Port Tressler"), "loc")
        self.assertEqual(self.mode(deep=2, place="Daymar", onBody=True), "loc")   # in space near a moon

    def test_hangar_at_station_is_local(self):
        self.assertEqual(self.mode(deep=2, place="Everus Harbor", landed=True), "loc")

    def test_landed_or_in_atmosphere_is_surface(self):
        self.assertEqual(self.mode(deep=2, place="Hurston", landed=True, onBody=True), "surf")
        self.assertEqual(self.mode(deep=1, place="Hurston", atmo=True, onBody=True), "surf")

    def test_orbit_is_surface(self):
        self.assertEqual(self.mode(sys="nyx", deep=1, place="Nyx I", onBody=True, near=True, local=False), "surf")
        self.assertEqual(self.mode(sys="nyx", deep=1, place="Nyx I", onBody=True, near=True, qt="aligning"), "sys")

    def test_gateways_at_their_true_distance(self):
        # they were drawn on a fixed ring at the rim: Stanton Gateway in Nyx is 27 Gm out, the stations 48
        self.assertNotIn("Math.cos(a)*200", sc_slate.SLATE_JS)
        self.assertNotIn("r[1]!=='city'&&r[1]!=='gate'", sc_slate.SLATE_JS)

    def test_gateway_hangar_is_not_surface(self):
        # Stanton Gateway hangar, 21:13: landed, hangar air (1.2 kg/m3) and a radar altitude
        self.assertEqual(self.mode(sys="nyx", deep=1, place="Stanton Gateway", landed=True, atmo=True, local=False), "sys")

    def test_surface_needs_places(self):
        self.assertEqual(self.mode(deep=1, place="Hurston", atmo=True, surf=False), "loc")
        self.assertEqual(self.mode(deep=2, place="Lorville", foot=True, onBody=True, surf=False), "loc")

    def test_on_foot(self):
        self.assertEqual(self.mode(deep=3, place="Lorville", foot=True, onBody=True), "surf")
        self.assertEqual(self.mode(deep=2, place="Port Tressler", foot=True), "loc")
        self.assertEqual(self.mode(deep=2, place="PSS Lambda", foot=True, eva=True, onBody=True), "loc")   # EVA floats

    def test_no_local_view_stays_on_system(self):
        # outside Stanton Gateway (Nyx): a gateway, nothing around a planet
        self.assertEqual(self.mode(sys="nyx", deep=1, place="Stanton Gateway", local=False), "sys")
        # near Nyx I, which has no moons or stations in the starmap
        self.assertEqual(self.mode(sys="nyx", deep=1, place="Nyx I", onBody=True, local=False), "sys")
        # landing there still goes to SURFACE
        self.assertEqual(self.mode(sys="nyx", deep=1, place="Nyx I", atmo=True, onBody=True, local=False), "surf")

    def test_system_follows(self):
        w = self.js("M.mapWant(%s)" % json.dumps(dict(BASE, sys="nyx")))
        self.assertEqual((w["sys"], w["mode"]), ("nyx", "sys"))
        self.assertIsNone(self.js("M.mapWant({sys:null})"))

    def test_a_chosen_map_stays_until_the_situation_changes(self):
        seat = dict(BASE, sys="nyx", deep=2, place="Levski")
        near = dict(seat, place="Nyx I", surf=True, onBody=True, near=True)
        def after(a, b):
            return self.js("(()=>{const a=M.mapWant(%s),b=M.mapWant(%s),r=M.mapFollow(a.key,b,true);return [r.apply,r.manual]})()" % (json.dumps(a), json.dumps(b)))
        for a, b in ((seat, seat), (seat, dict(seat, place="Glaciem Alpha")), (seat, dict(seat, qt="traveling")), (near, dict(near, landed=True))):
            self.assertEqual(after(a, b), [False, True], b)          # another place, a jump, landing: you are still looking at it
        for a, b in ((seat, near), (near, seat), (near, dict(near, foot=True)), (seat, dict(seat, sys="pyro"))):
            self.assertEqual(after(a, b), [True, False], b)
        got = self.js("M.mapFollow('',M.mapWant(%s),false)" % json.dumps(seat))
        self.assertTrue(got["apply"])


@unittest.skipUnless(NODE, "node not installed")
class QtRouteTests(_Node):
    Q = {"target": "990902384811", "id": "990902384811", "fuel": 129.05, "surface": True, "from": "Nyx I", "t": 1000}

    def route(self, Q, QS, now, done=None):
        return self.js("M.qtRoute(%s,%s,%s,%s)" % (json.dumps(Q), json.dumps(QS), now, json.dumps(done)))

    def test_set_route_shows_fuel_and_surface(self):
        r = self.route(self.Q, {"state": "idle"}, 1060)
        self.assertEqual((r["on"], r["name"], r["surface"]), ("set", None, True))   # numeric id is no name
        self.assertEqual(self.js("M.qtRouteText(%s)" % json.dumps(r)), "QT ROUTE SET · fuel 129 · surface")

    def test_named_target_and_big_fuel(self):
        r = self.route(dict(self.Q, target="Orison", surface=False, fuel=678464.0), {}, 1060)
        self.assertEqual(self.js("M.qtRouteText(%s)" % json.dumps(r)), "QT ROUTE SET · Orison · fuel 678,464")

    def test_stream_names_destination(self):
        r = self.route(self.Q, {"state": "traveling", "dest": "Nyx I", "eta": 41, "dist": 3.3e10}, 1100)
        self.assertEqual((r["on"], r["name"], r["eta"]), ("traveling", "Nyx I", 41))
        self.assertEqual(self.js("M.qtRouteText(%s)" % json.dumps(r)), "QT → Nyx I · surface")
        r = self.route(None, {"state": "aligning", "dest": "Nyx I"}, 1100)
        self.assertEqual(self.js("M.qtRouteText(%s)" % json.dumps(r)), "QT SPOOL → Nyx I")

    def test_stale_pick_doesnt_mark_a_new_jump(self):
        r = self.route(self.Q, {"state": "traveling", "dest": "Nyx I"}, 1000 + 2400)
        self.assertEqual((r["name"], r["surface"], r["fuel"]), ("Nyx I", False, None))
        r = self.route(self.Q, {"state": "traveling", "dest": "Nyx I"}, 1100, 1000)   # that pick was flown already
        self.assertFalse(r["surface"])

    def test_route_clears(self):
        self.assertIsNone(self.route(self.Q, {"state": "idle"}, 1000 + 1801))           # after 30 min
        self.assertIsNone(self.route(self.Q, {"state": "idle"}, 1060, 1000))            # its jump ended
        self.assertIsNotNone(self.route(dict(self.Q, t=1200), {"state": "idle"}, 1260, 1000))   # newer pick
        self.assertIsNone(self.route(dict(self.Q, fuel=None), {"state": "idle"}, 1060))  # no route calculated
        self.assertIsNone(self.route(None, {"state": "idle"}, 1060))

    def test_surface_place_in_objective(self):
        names = ["Warrior's Pride Depot", "Covalex Center R1YW67", "Depot", "Pride"]
        got = self.js("[%s].map(t=>M.surfIn(t,%s))" % (",".join(json.dumps(t) for t in (
            "Recover Lockbox from Warrior's Pride Depot", "Deliver to covalex center r1yw67",
            "Go to the Depotville outpost", "Defeat Hostile Ships", None)), json.dumps(names)))
        self.assertEqual(got, ["Warrior's Pride Depot", "Covalex Center R1YW67", None, None, None])


class MapPageTests(unittest.TestCase):
    def test_wired(self):
        js = sc_slate.SLATE_JS
        self.assertIn("mapFollow(MAPF.key", js)
        self.assertEqual(js.count("MAPF.manual=true"), 5)   # system, surface place, local place, phone mode, map mode
        self.assertNotIn("MAPSET", js)
        self.assertIn("mapWant(", sc_slate.slate_html())
        self.assertIn("qtRoute(G.qt", js)
        self.assertIn(":surfOf([cur", js)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(NODE, "node not installed")
class QtPositionTests(_Node):
    """QT position estimate, checked against the 2026-12-22 Galaxy jumps in Nyx."""
    A = {"x": 6.4693, "y": -3.7944, "gate": False, "name": "Nyx I"}
    B = {"x": -13.4999, "y": -23.3827, "gate": True, "name": "Stanton Gateway"}

    def test_curve(self):
        got = self.js("[0,0.25,0.5,0.75,1,1.2].map(M.qtCurve)")
        self.assertEqual(got, [0, 0.125, 0.5, 0.875, 1, 1])

    def run_steps(self, steps):
        a, b = json.dumps(self.A), json.dumps(self.B)
        js = "(()=>{let T={};const out=[];for(const [st,d,eta,t,fix] of %s){T=M.qtStep(T,st,d,eta,t,%s,%s,'nyx',fix||null);" \
             "out.push(JSON.parse(JSON.stringify(T)))}return out})()" % (json.dumps(steps), a, b)
        return self.js(js)

    def test_progress_from_remaining_distance(self):
        out = self.run_steps([["aligning", None, None, 0], ["traveling", 27.972e9, 147.5, 1],
                              ["traveling", 13.986e9, 74.0, 74]])
        self.assertIsNone(out[0]["run"])
        self.assertAlmostEqual(out[1]["run"]["p"], 0, places=3)
        self.assertAlmostEqual(out[2]["run"]["p"], 0.5, places=3)

    def test_cut_short_leaves_an_estimate(self):
        # 18:28 jump Nyx I -> Stanton Gateway, cancelled at 90.6 %
        out = self.run_steps([["traveling", 27.973e9, 147.5, 0], ["traveling", 2.627e9, 32.0, 115],
                              ["idle", None, None, 116], ["cooldown", None, None, 117]])
        cut = out[-1]["cut"]
        self.assertAlmostEqual(cut["p"], 0.9061, places=3)
        self.assertAlmostEqual(cut["x"], -11.62, places=1)
        self.assertAlmostEqual(cut["y"], -21.54, places=1)
        self.assertEqual(cut["to"], "Stanton Gateway")

    def test_arrival_leaves_no_estimate(self):
        out = self.run_steps([["traveling", 27.972e9, 147.5, 0], ["traveling", 1e6, 0.1, 147],
                              ["idle", None, None, 148]])
        self.assertIsNone(out[-1]["cut"])
        self.assertIsNone(out[-1]["run"])

    def test_estimate_clears_on_a_new_place_and_starts_the_next_jump(self):
        steps = [["traveling", 27.973e9, 147.5, 0], ["traveling", 2.627e9, 32.0, 115], ["idle", None, None, 116]]
        # the stream kept naming the start at the cut: that stale name holds the estimate
        stale = [["traveling", 27.973e9, 147.5, 0, "Nyx I"], ["traveling", 2.627e9, 32.0, 115, "Nyx I"],
                 ["idle", None, None, 116, "Nyx I"], ["idle", None, None, 900, "Nyx I"]]
        self.assertIsNotNone(self.run_steps(stale)[-1]["cut"])
        back = self.run_steps(steps + [["idle", None, None, 900, "Nyx I"]])[-1]
        self.assertIsNone(back["cut"])              # named again after naming nothing: a real fix
        gone = self.run_steps(steps + [["idle", None, None, 900, "Levski"]])[-1]
        self.assertIsNone(gone["cut"])
        nxt = self.run_steps(steps + [["traveling", 2.624e9, 45.5, 4000]])[-1]
        self.assertIsNone(nxt["cut"])
        self.assertAlmostEqual(nxt["run"]["a"]["x"], -11.62, places=1)   # the resumed jump starts at the estimate

    def test_no_distance_uses_the_curve(self):
        out = self.run_steps([["traveling", None, 100.0, 0], ["traveling", None, None, 50]])
        self.assertAlmostEqual(out[-1]["run"]["p"], 0.5, places=3)

    def test_missing_destination_matched_by_distance(self):
        cands = [self.B, {"x": -9.6417, "y": -11.4907, "gate": False, "name": "Levski"}]
        got = self.js("M.qtGuess(%s, 27.973e9, %s)" % (json.dumps(self.A), json.dumps(cands)))
        self.assertEqual(got["name"], "Stanton Gateway")
        self.assertIsNone(self.js("M.qtGuess(%s, 40e9, %s)" % (json.dumps(self.A), json.dumps(cands))))

    def test_short_hop_to_the_gateway_leaves_no_estimate(self):
        # 21:10 the 50 km hop from the QT arrival point to Stanton Gateway
        out = self.run_steps([["traveling", 5.0e4, 8.0, 0, "Stanton Gateway"], ["traveling", 7.6e3, 2.0, 6, "Stanton Gateway"],
                              ["idle", None, None, 7, "Stanton Gateway"]])
        self.assertIsNone(out[-1]["cut"])

    def here(self, steps, sys="nyx"):
        a, b = json.dumps(self.A), json.dumps(self.B)
        return self.js("(()=>{let T={};const out=[];for(const [st,d,eta,t,fix] of %s){T=M.qtStep(T,st,d,eta,t,%s,%s,'nyx',"
                       "fix||null);out.push(M.qtHere(T,'%s'))}return out})()" % (json.dumps(steps), a, b, sys))

    def gm(self, h, e):
        return ((h["x"] - e["x"]) ** 2 + (h["y"] - e["y"]) ** 2) ** 0.5

    def test_distances_follow_the_jump(self):
        # the recorded 18:28 jump, Nyx I -> Stanton Gateway, cut at 90.6 %
        out = self.here([["idle", None, None, 0], ["traveling", 27.973e9, 147.5, 1], ["traveling", 13.986e9, 74, 74],
                         ["traveling", 2.627e9, 32.0, 115], ["idle", None, None, 116], ["idle", None, None, 200, "Levski"]])
        self.assertIsNone(out[0])                                   # no jump: the named place answers
        self.assertAlmostEqual(self.gm(out[1], self.A), 0, places=1)
        self.assertAlmostEqual(self.gm(out[2], self.A), self.gm(out[2], self.B), places=1)   # halfway
        self.assertAlmostEqual(self.gm(out[3], self.B), 2.63, places=1)
        self.assertEqual([o and o["how"] for o in out], [None, "jump", "jump", "jump", "cut", None])

    def test_stanton_gateway_height_names_the_target(self):
        # 2026-12-24 microTech -> Nyx Gateway, 88.193 Gm, no destination name sent. The gateway is 20.2 Gm
        # off the plane: a flat map measures 85.85 and MIC-L3 looks closer.
        rows = json.loads(re.search(r'const STARMAP=(\{.*?\});', sc_slate.slate_html()).group(1))["stanton"]
        pts = [{"x": r[3], "y": r[4], "z": r[5] if len(r) > 5 else 0, "gate": r[1] == "gate", "name": r[0]}
               for r in rows if r[1] not in ("poi", "star")]
        a = next(p for p in pts if p["name"] == "New Babbage")
        got = self.js("(()=>{const C=%s,A=%s;let T=M.qtStep({},'traveling',88.1927e9,431.9,0,A,null,'stanton','New Babbage',C);"
                      "T=M.qtStep(T,'traveling',44.09635e9,215,216,A,null,'stanton','New Babbage',C);"
                      "return [T.run.b.name,M.qtHere(T,'stanton')]})()" % (json.dumps(pts), json.dumps(a)))
        self.assertEqual(got[0], "Nyx Gateway")
        self.assertAlmostEqual(got[1]["z"], 10.1, places=1)

    def test_gateway_names_shared_between_systems(self):
        has = "(k,n)=>({nyx:['Pyro Gateway'],pyro:['Nyx Gateway'],stanton:['Nyx Gateway','Pyro Gateway']}[k].includes(n)?n:null)"
        find = lambda path, live, last: self.js("M.findPlace(%s,M.sysOrder(['nyx','pyro','stanton'],%s,%s),%s)" % (
            json.dumps(path), json.dumps(live), json.dumps(last), has))
        path = ["Stanton System", "Stanton", "Nyx Gateway"]
        self.assertEqual(find(path, "stanton", "nyx"), {"sys": "stanton", "name": "Nyx Gateway"})
        self.assertEqual(find(["Nyx Gateway"], None, "stanton")["sys"], "stanton")   # log only: where you were
        self.assertIsNone(find(["Stanton System", "Levski"], "stanton", "nyx"))

    def test_ground_height_only_in_radar_range(self):
        # Nyx I, 2026-12-24: 124 m over the ground at altitude 5602. Above 500 m the radar repeats the altitude.
        self.assertEqual(self.js("[123.67,0,498.9,4537.6,null].map(M.groundH)"), [123.67, 0, 498.9, None, None])

    def test_arrival_in_open_space_names_the_destination(self):
        out = self.run_steps([["traveling", 27.972e9, 147.5, 0], ["traveling", 1e6, 0.1, 147], ["idle", None, None, 148],
                              ["idle", None, None, 149]])
        self.assertEqual([o["at"] for o in out], [None, None, "Stanton Gateway", None])
        # 2026-12-22: 16.307 Gm from Stanton Gateway to a spot the map doesn't have
        got = self.js("(()=>{const a=%s;let T=M.qtStep({},'traveling',16.307e9,90,0,a,null,'nyx',null,[a]);"
                      "T=M.qtStep(T,'traveling',2e6,1,90,a,null,'nyx',null,[a]);"
                      "return M.qtStep(T,'idle',null,null,91,a,null,'nyx',null,[a])})()" % json.dumps(self.B))
        self.assertEqual(got, {"run": None, "cut": None, "at": ""})

    def test_jump_stopped_and_resumed_keeps_its_route(self):
        # 2026-12-24 15:58: microTech -> Nyx Gateway, stopped 52.6 Gm out, jumped again. No names sent.
        # beta.17 drew the second leg from microTech to ARC-L3
        rows = json.loads(re.search(r'const STARMAP=(\{.*?\});', sc_slate.slate_html()).group(1))["stanton"]
        pts = [{"x": r[3], "y": r[4], "z": r[5] if len(r) > 5 else 0, "gate": r[1] == "gate", "name": r[0]}
               for r in rows if r[1] not in ("poi", "star")]
        mt = next(p for p in pts if p["name"] == "microTech")
        steps = [["traveling", 88.193e9, 0], ["traveling", 52.6e9, 150], ["idle", None, 151], ["cooldown", None, 152],
                 ["traveling", 52.476e9, 163], ["traveling", 24.592e9, 283]]
        out = self.js("(()=>{const C=%s,A=%s;let T={};return %s.map(([s,d,t])=>{T=M.qtStep(T,s,d,null,t,A,null,'stanton',null,C);"
                      "return JSON.parse(JSON.stringify(T))})})()" % (json.dumps(pts), json.dumps(mt), json.dumps(steps)))
        self.assertEqual(out[1]["run"]["b"]["name"], "Nyx Gateway")
        self.assertEqual(out[3]["cut"]["to"], "Nyx Gateway")
        self.assertEqual((out[4]["run"]["a"]["name"], out[4]["run"]["b"]["name"]), (None, "Nyx Gateway"))
        self.assertAlmostEqual(out[5]["run"]["p"], 0.531, places=2)

    def test_low_altitude_warning(self):
        f = lambda **k: dict({"gnd": None, "vsi": 0, "speed": 80, "gear": "RETRACTED", "landed": False}, **k)
        one = lambda i: self.js("M.lowAlt(null,%s,0).w" % json.dumps(i))
        self.assertEqual(one(f(gnd=224, vsi=-92, speed=177)), "pull")        # Nyx I, 2026-12-24 14:26
        self.assertEqual(one(f(gnd=224, vsi=-40)), "sink")                   # early, amber
        self.assertIsNone(one(f(gnd=400, vsi=-40)))
        self.assertIsNone(one(f(gnd=12, vsi=-9, speed=9, gear="DEPLOYED")))  # a normal landing
        self.assertEqual(one(f(gnd=18, vsi=-18, speed=18, gear="DEPLOYED")), "sink")
        self.assertEqual(one(f(gnd=22, vsi=-2, speed=3)), "gear")
        self.assertIsNone(one(f(gnd=22, vsi=-2, speed=3, gear="DEPLOYING")))
        self.assertIsNone(one(f(gnd=None, vsi=-90)))                         # over 500 m
        self.assertIsNone(one(f(gnd=20, vsi=-20, gear=None)))                # no landing gear
        self.assertIsNone(one(f(gnd=1, vsi=-20, landed=True)))
        # the user's Zeus, nose down, 2026-12-25: braked at 48 m, touched at 28 m, no warning. The length counts now
        self.assertEqual(one(f(gnd=71, vsi=-19.6, speed=20, len=46)), "pull")
        # room to stop: twice the speed needs more than twice the height
        self.assertEqual(one(f(gnd=350, vsi=-60, speed=60, len=46)), "pull")
        self.assertIsNone(one(f(gnd=350, vsi=-40, speed=40, len=46)))
        self.assertEqual(one(f(gnd=125, vsi=-19.6, speed=20, len=110)), "pull")  # long ships brake worse
        self.assertEqual(one(f(gnd=100, vsi=-19.6, speed=20, len=46)), "sink")
        self.assertIsNone(one(f(gnd=160, vsi=-19.6, speed=20, len=46)))
        self.assertEqual(one(f(gnd=80, vsi=-19.6, speed=20)), "sink")
        # over 500 m the ground comes from the last level seen: here 3000 m, 4 s earlier
        up = [f(gnd=480, alt=3480, vsi=60)] + [f(alt=3600 + 100 * k, vsi=60) for k in range(4)]
        run = lambda q: self.js("(()=>{let S=null;return %s.map((i,k)=>(S=M.lowAlt(S,i,k)).w)})()" % json.dumps(q))
        self.assertEqual(run(up + [f(alt=3800, vsi=-120, speed=130, len=46)])[-1], "pull")
        self.assertIsNone(run(up + [f(alt=3800, vsi=-30, speed=130, len=46)])[-1])
        # ground never seen: amber when too fast for the radar's 500 m, nothing high up
        self.assertEqual(one(f(alt=6000, vsi=-120)), "sink")
        self.assertIsNone(one(f(alt=9000, vsi=-250)))
        self.assertEqual(one(f(alt=600, vsi=-90)), "pull")
        # one frame without radar in a bank keeps it, then it goes
        seq = [f(gnd=50, vsi=-30), f(vsi=-30), f(gnd=300, vsi=5), f(gnd=300, vsi=5)]
        got = self.js("(()=>{let S=null;return %s.map((i,k)=>(S=M.lowAlt(S,i,k*.4)).w)})()" % json.dumps(seq))
        self.assertEqual(got, ["pull", "pull", None, None])

    def test_exact_position(self):
        """read off r_displayinfo: once, not in a jump, until a new place is named, and the next jump starts there"""
        pos = {"x": -13.4133, "y": -23.2977, "z": 0, "t": 50, "age": 2}
        got = self.js("""(()=>{const p=%s,e=M.qtExact({},p,'nyx','Stanton Gateway',null);
          const s=(T,st,fix,d)=>M.qtStep(T,st,d,null,60,null,null,'nyx',fix,[]);
          return [M.qtHere(e,'nyx'),M.qtExact({},p,'nyx',null,50),M.qtExact({},{...p,age:30},'nyx',null,null),M.qtExact({run:{}},p,'nyx',null,null),
            !!s(e,'idle','Stanton Gateway').cut,!!s(e,'idle','Nyx I').cut,s(e,'traveling',null,2e10).run.a.x]})()""" % json.dumps(pos))
        self.assertEqual(got, [{"x": -13.4133, "y": -23.2977, "z": 0, "how": "exact"}, None, None, None, True, False, -13.4133])

    def test_low_altitude_rising_ground(self):
        def run(gnd, **k):
            i = [dict({"gnd": g, "vsi": 0, "speed": 200, "gear": "RETRACTED", "landed": False}, **k) for g in gnd]
            return self.js("(()=>{let S=null;return %s.map((i,k)=>(S=M.lowAlt(S,i,k*.1)).w)})()" % json.dumps(i))
        hill = [400 - 10 * n for n in range(36)]                    # level flight, the ground comes up at 100 m/s
        got = run(hill)
        self.assertEqual(got[-1], "pull")
        self.assertIsNone(got[10])                                  # 300 m, 3 s away
        self.assertNotIn("pull", run(hill, gear="DEPLOYED"))
        self.assertNotIn("pull", run(hill, speed=20))
        self.assertNotIn("pull", run([300] * 10 + [120] + [300] * 10))  # one frame over a tower
        self.assertNotIn("pull", run([200] * 30))

    def test_lagrange_names(self):
        names = ["HUR-L1 Green Glade Station", "CRU-L4 Shallow Fields Clinic", "CRU L2", "ARC L1-A", "PYR1 L4",
                 "HUR-L5", "Levski", "New Babbage", "", None]
        self.assertEqual(self.js("%s.map(M.lName)" % json.dumps(names)),
                         ["HUR-L1", "CRU-L4", "CRU-L2", "ARC-L1", "PYR1-L4", "HUR-L5", None, None, None, None])

    def test_no_estimate_for_short_hops_or_another_system(self):
        self.assertEqual(self.here([["traveling", 5.0e4, 8.0, 0]]), [None])
        self.assertEqual(self.here([["traveling", 27.973e9, 147.5, 0]], sys="pyro"), [None])

