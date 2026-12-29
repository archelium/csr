"""The slate's data model (pure JS in sc_slate.SLATE_MODEL_JS) run in Node against real 4.10 frames."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.tlm_helpers import read_desc, read_raw  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_ships  # noqa: E402
import sc_telemetry as tlm  # noqa: E402

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "telemetry")
NODE = shutil.which("node")
HARNESS = """const fs=require('fs');const m=require('./model.js');
const p=JSON.parse(fs.readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify({model:m.slateModel(p.payload,p.ship),levels:p.levels.map(m.annunciatorLevel)}));"""


def frame(name, which):
    s = tlm.Schema.from_blobs(read_desc(os.path.join(FIX, name + ".bin.desc")))
    raw = read_raw(os.path.join(FIX, name + ".bin"))
    msg = raw[len(raw) // 2][1] if which == "middle" else raw[-1][1]
    f = s.decode(tlm.RESP_TYPE, msg)
    return {k: v for k, v in f.items() if k != "events"}


def payload(snapshot, state="live", events=None, log=None, names=None):
    return {"state": state, "reason": "", "snapshot": snapshot, "events": events or [], "log": log,
            "names": names or {}}


@unittest.skipUnless(NODE, "node not installed")
class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        with open(os.path.join(cls._td.name, "model.js"), "w", encoding="utf-8") as fh:
            fh.write(sc_slate.SLATE_MODEL_JS)
        with open(os.path.join(cls._td.name, "run.js"), "w", encoding="utf-8") as fh:
            fh.write(HARNESS)

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def run_model(self, p, ship=None, levels=()):
        r = subprocess.run([NODE, "run.js"], cwd=self._td.name, capture_output=True, text=True,
                           input=json.dumps({"payload": p, "ship": ship, "levels": list(levels)}, default=str),
                           timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_fast_frame_goes_into_the_last_payload(self):
        base = {"t": 10, "state": "live", "snapshot": {"vehicle": {"state": {
            "class_name": "A", "health": 1, "shields": {"level": 1}, "doors": {"open_state": "OPEN"},
            "flight": {"instruments": {"speed": 5, "radar_altitude": 90}, "settings": {"esp": {}}}}}}}
        fast = {"t": 11, "v": {"class_name": "A", "health": 0.5, "flight": {"instruments": {"speed": 7}}}}
        js = "const m=require('./model.js'),b=%s,f=%s,c=x=>JSON.parse(JSON.stringify(x));const p=c(b);" \
             "const r=[m.fastInto(p,f),p.snapshot.vehicle.state,m.fastInto(c(b),{...f,t:9})," \
             "m.fastInto(c(b),{...f,v:{...f.v,class_name:'B'}}),m.fastInto({snapshot:{}},f),m.fastInto(null,f)];" \
             "process.stdout.write(JSON.stringify(r))" % (json.dumps(base), json.dumps(fast))
        r = subprocess.run([NODE, "-e", js], cwd=self._td.name, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        ok, st, older, other_ship, no_ship, nothing = json.loads(r.stdout)
        self.assertEqual((ok, older, other_ship, no_ship, nothing), (True, False, False, False, False))
        # moved numbers replaced, fields the frame lacks gone, slow blocks kept
        self.assertEqual(st, {"class_name": "A", "health": 0.5, "doors": {"open_state": "OPEN"},
                              "flight": {"instruments": {"speed": 7}, "settings": {"esp": {}}}})

    def test_standing_still_is_speed_0(self):
        """the game leaves a speed of 0 out. Unknown would flip the horizon card to NO FLIGHT DATA and back"""
        def speed(ins, **st):
            v = dict({"class_name": "MRAI_Pulse", "flight": {"instruments": ins}}, **st)
            m = self.run_model({"state": "live", "snapshot": {"actor": {"state": {"locomotion": "SEATED", "crew_role": "PILOT"}},
                                                              "vehicle": {"state": v}}})
            return (m.get("model") or m)["flight"]["speed"]
        self.assertEqual(speed({"radar_altitude": 1.3, "boost": {"reserves": 1}}), 0)
        self.assertEqual(speed({"speed": 0.4}), 0.4)
        self.assertIsNone(speed({}))
        self.assertIsNone(speed({"boost": {}}, quantum_travel={"state": "TRAVELING"}))

    def test_open_vehicles_have_no_cabin(self):
        """2026-12-25: out of the hangar on a Dragonfly the game sent -273 C and no air at once"""
        def cabin(cls):
            m = self.run_model({"state": "live", "snapshot": {"actor": {"state": {"locomotion": "SEATED", "crew_role": "PILOT"}, "environment": {"external_temperature": -273.15}},
                                                              "vehicle": {"state": {"class_name": cls}}}}, ship=sc_slate_ships.ship_payload(cls))["model"]
            self.assertEqual(m["env"]["breathable"], False)
            return m["env"]["cabin"]
        for c in ("DRAK_Dragonfly_Pink", "MRAI_Pulse", "TMBL_Cyclone"):
            self.assertFalse(cabin(c), c)
        for c in ("RSI_Ursa_Rover", "ANVL_Ballista", "ANVL_Spartan", "RSI_Zeus_ES", "TMBL_Nova"):
            self.assertTrue(cabin(c), c)

    def test_master_mode_from_annunciators(self):
        def snap(**ann):
            return {"actor": {"state": {"locomotion": "SEATED", "crew_role": "PILOT"}},
                    "vehicle": {"state": {"class_name": "DRAK_Marauder", "annunciators": ann}}}
        nav = self.run_model(payload(snap(shld="OFF", qdrv="NOMINAL", thr="MAJOR_ON")))["model"]
        self.assertEqual(nav["flight"]["master"], "nav")
        self.assertEqual(nav["ann"]["thr"], "ok")              # engines held by quantum travel, not damage
        scm = self.run_model(payload(snap(shld="NOMINAL", qdrv="OFF", thr="MINOR_ON", hit="MAJOR_FLASHING")))["model"]
        self.assertEqual(scm["flight"]["master"], "scm")
        self.assertEqual(scm["ann"]["thr"], "min")
        self.assertEqual(scm["ann"]["hit"], "maj")
        self.assertTrue(scm["threat"])

    def test_event_burst_counts_once(self):
        # 5.0 sent one downing as four events 60 ms apart
        evs = [{"t": 1000.0 + i * 0.06, "type": "ACTOR_DOWNED"} for i in range(4)]
        evs += [{"t": 1200.0, "type": "ACTOR_DEAD"}, {"t": 1300.0, "type": "ACTOR_DOWNED"}]
        snap = {"actor": {"state": {"locomotion": "ON_FOOT"}}}
        m = self.run_model(payload(snap, events=evs))["model"]
        self.assertEqual((m["events"]["downed"], m["events"]["dead"]), (2, 1))

    def test_410_fixture_flight(self):
        snap = frame("live-4.10-takeoff", "middle")
        m = self.run_model(payload(snap, names={"klwe_laserrepeater_s3": "CF-337 Panther Repeater"}),
                           ship=sc_slate_ships.ship_payload("DRAK_Marauder"))["model"]
        self.assertTrue(m["live"])
        self.assertEqual(m["seat"], "pilot")
        self.assertEqual(m["ship"]["cls"], "DRAK_Marauder")
        self.assertEqual(m["ship"]["name"], "DRAK_Marauder")
        self.assertIsNone(m["flight"]["alt"])                  # 3.4e38 = no reference body
        self.assertAlmostEqual(m["flight"]["speed"], 929.9, delta=60)
        self.assertIsNone(m["hull"])                           # not in LIVE 4.10
        self.assertIsNone(m["shields"]["faces"])
        self.assertEqual(m["flight"]["master"], "nav")        # 4.10: from shields off + quantum drive on
        self.assertTrue(m["flight"]["masterGuess"])
        self.assertEqual(m["ann"]["wpn"], "min")
        self.assertEqual(m["cm"]["decoy"], 48)
        self.assertEqual(m["weapons"][0][0], "CF-337 Panther Repeater")
        self.assertEqual(m["weapons"][0][1], "S3")
        self.assertTrue(m["ifcs"]["ifcs_coupled"]["active"])
        self.assertTrue(m["power"]["engines"])
        self.assertEqual(m["wallet"], 1000000)
        self.assertEqual(m["vitals"]["o2"], 100)
        self.assertFalse(m["threat"])

    def test_410_fixture_on_foot(self):
        m = self.run_model(payload(frame("live-4.10-landing", "last")))["model"]
        self.assertEqual(m["seat"], "foot")
        self.assertIsNone(m["ship"])
        self.assertEqual(m["weapons"], [])

    def test_waiting(self):
        m = self.run_model({"state": "waiting", "snapshot": {}, "events": []})["model"]
        self.assertFalse(m["live"])
        self.assertTrue(m["wait"])
        self.assertEqual(m["log"]["notices"], [])
        self.assertIsNone(m["seat"])

    def test_threat(self):
        snap = {"vehicle": {"state": {"class_name": "AEGS_Gladius", "name": "AEGS_Gladius_123456789",
                                      "annunciators": {"misl": "MAJOR_ON", "hit": "NOMINAL"}}},
                "actor": {"state": {"locomotion": "SEATED", "crew_role": "PILOT"}}}
        m = self.run_model(payload(snap))["model"]
        self.assertTrue(m["threat"])
        self.assertEqual(m["ann"]["misl"], "maj")

    def test_no_missile_warning_in_a_jump(self):
        # 2026-12-29: a missile warning went on after quantum travelling away
        for state, misl, threat in (("TRAVELING", "off", False), ("ALIGNING", "maj", True), ("COOLDOWN", "maj", True), ("IDLE", "maj", True), (None, "maj", True)):
            snap = {"vehicle": {"state": {"class_name": "AEGS_Gladius", "annunciators": {"misl": "MAJOR_FLASHING", "hit": "NOMINAL"}, "quantum_travel": {"state": state}}},
                    "actor": {"state": {"locomotion": "SEATED", "crew_role": "PILOT"}}}
            m = self.run_model(payload(snap))["model"]
            self.assertEqual((m["ann"]["misl"], m["threat"]), (misl, threat), state)

    def test_5_0_shields_and_hull(self):
        snap = {"vehicle": {"state": {"class_name": "AEGS_Gladius", "health": 0.62,
                                      "shields": {"level": 0.8, "faces": [0.18, 0.84, 0.62, 0.79]},
                                      "master_mode": {"mode": "NAVIGATION", "spooled": True}}},
                "actor": {"state": {"locomotion": "SEATED", "crew_role": "PILOT"}}}
        m = self.run_model(payload(snap))["model"]
        self.assertEqual(m["shields"]["faces"], [18, 84, 62, 79])
        self.assertEqual(m["shields"]["bubble"], 80)
        self.assertEqual(m["hull"], 62)
        self.assertEqual(m["flight"]["master"], "nav")

    def test_annunciator_levels(self):
        out = self.run_model(payload({}), levels=["NOMINAL", "MINOR_ON", "MINOR_FLASHING", "MAJOR_ON",
                                                  "MAJOR_FLASHING", "OFF", None])["levels"]
        self.assertEqual(out, ["ok", "min", "min", "maj", "maj", "off", "off"])

    # ---- LIVE 5.0.205 frames from the first 5.0 session (2026-12-21), name and wallet scrubbed ----
    def live50(self, name, **kw):
        with open(os.path.join(FIX, "live50_frames.json"), encoding="utf-8") as fh:
            return self.run_model(payload(json.load(fh)[name], **kw))["model"]

    def test_50_seat_from_name_and_operator_mode(self):
        self.assertEqual(self.live50("corsair_turret")["seat"], "gunner")
        # remote turret console: crew_role stays CREW, operator mode says TURRET
        self.assertEqual(self.live50("galaxy_remote_turret")["seat"], "gunner")
        # copilot who can't fly: CREW, own guns
        self.assertEqual(self.live50("corsair_copilot")["seat"], "crew")
        # second seat that flies when the pilot seat is empty reads PILOT
        m = self.live50("hornet_copilot")
        self.assertEqual(m["seat"], "pilot")
        self.assertEqual(m["seatName"], "ANVL_Hornet_F7CM_Mk2_Seat_Copilot")
        self.assertIsNone(self.live50("eva")["seatName"])

    def test_50_ifcs_on_is_active(self):
        off = self.live50("corsair_decoupled")["ifcs"]["ifcs_coupled"]
        self.assertIs(off["on"], False)
        self.assertIs(self.live50("ghost_space")["ifcs"]["ifcs_coupled"]["on"], True)

    def test_50_quantum_replaces_speed(self):
        m = self.live50("galaxy_qt")
        self.assertIsNone(m["flight"]["speed"])          # the game sends a flat 112 m/s while travelling
        q = m["flight"]["quantum"]
        self.assertEqual((q["state"], q["dest"]), ("traveling", "Nyx I"))
        self.assertEqual(round(q["eta"]), 119)
        self.assertAlmostEqual(q["dist"], 33390993606.4, places=0)
        g = self.live50("ghost_space")["flight"]
        self.assertEqual(g["quantum"]["state"], "off")
        self.assertIsNotNone(g["speed"])

    def test_50_g_meter(self):
        f = self.live50("corsair_decoupled")["flight"]   # g_meter {max: 860.8}: no current = 0 g, max is junk
        self.assertEqual(f["g"], 0)
        self.assertIsNone(f["gMax"])
        f = self.live50("ghost_space")["flight"]
        self.assertAlmostEqual(f["g"], 1.0003, places=3)
        self.assertAlmostEqual(f["gMax"], 4.2091, places=3)

    def test_50_seat_readings_are_the_cabin(self):
        self.assertIs(self.live50("ghost_space")["env"]["cabin"], True)
        e = self.live50("eva")
        self.assertIs(e["env"]["cabin"], False)
        self.assertEqual(e["env"]["temp"], -0.1)
        self.assertIs(e["env"]["breathable"], False)       # left out = false
        self.assertEqual(e["vitals"]["gravity"], 0)        # left out = 0
        self.assertEqual(e["env"]["rad"], 0)

    def test_50_shield_sides(self):
        q = self.live50("corsair_turret")["shields"]
        self.assertEqual((q["layout"], q["sides"]), ("quadrant", {"F": 100, "B": 100, "L": 100, "R": 100}))
        b = self.live50("ghost_space")["shields"]
        self.assertEqual((b["layout"], b["sides"]), ("bubble", {"F": 100, "B": 100, "L": 100, "R": 100}))
        snap = {"vehicle": {"state": {"shields": {"faces": [0.1, 0.2, 0.3, 0.4]}}},
                "actor": {"state": {"locomotion": "SEATED", "crew_role": "PILOT"}}}
        s = self.run_model(payload(snap))["model"]["shields"]
        self.assertEqual(s["sides"], {"F": 10, "B": 20, "L": 30, "R": 40})   # SDK order: front, back, left, right

    def test_50_weapons_carry_ids_in_a_stable_order(self):
        w = self.live50("ghost_space")["weapons"]
        self.assertEqual(len(w), 6)
        self.assertTrue(all(x[5] for x in w))
        keys = [(x[6], x[5]) for x in w]
        self.assertEqual(keys, sorted(keys))             # by class, then id: same order every frame

    def test_50_place_from_location(self):
        self.assertEqual(self.live50("eva")["place"], "People's Service Station Lambda")
        self.assertEqual(self.live50("eva")["system"], "nyx")
        self.assertEqual(self.live50("eva")["placePath"], ["Nyx System", "Nyx", "People's Service Station Lambda"])
        self.assertEqual(self.live50("galaxy_qt")["place"], "Nyx System")   # in quantum, only the system

    def test_ground_vehicle_gets_no_master_mode_guess(self):
        # NAV/SCM is guessed from the shield and quantum lights on 4.10 ships; never on a rover
        snap = {"actor": {"state": {"locomotion": "SEATED", "crew_role": "PILOT"}},
                "vehicle": {"state": {"class_name": "TMBL_Cyclone", "type": "GROUND",
                                      "annunciators": {"shld": "NOMINAL", "qdrv": "OFF"}}}}
        self.assertIsNone(self.run_model(payload(snap))["model"]["flight"]["master"])

    def test_events_counted(self):
        p = payload({}, events=[{"t": 1, "type": "ACTOR_DOWNED"}, {"t": 2, "type": "ACTOR_DEAD"},
                                {"t": 3, "type": "ACTOR_ENTER_SEAT"}, {"t": 4, "type": "ACTOR_ENTER_SEAT"}])
        m = self.run_model(p)["model"]
        self.assertEqual(m["events"], {"downed": 1, "dead": 1, "respawn": 0, "seat": 2})


if __name__ == "__main__":
    unittest.main()
