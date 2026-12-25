"""Kestrel's Master Warning: when it shows, when it goes, directions and the component data."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

import sc_slate
import sc_slate_meshes
import sc_slate_ships
import sc_slate_snd
import sc_slate_warn
import sc_stats

NODE = shutil.which("node")


def run(expr, js=sc_slate_warn.WARN_MODEL_JS):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as fh:
        fh.write(js + "\nconst BASE={live:true,seat:'pilot',ship:'RSI_Galaxy',groups:[],power:{powerplants:true,engines:true,weapons:true},"
                 "landed:false,hull:100,rate:null,dn:false,lost:null,hit:99,key:99};"
                 "const go=(L)=>{let S=null;return L.map(([t,o])=>{S=warnStep(S,Object.assign({},BASE,o),t);return S.on?S.on+(S.min?' min':'')+(S.ack?' ack':''):null})};"
                 "console.log(JSON.stringify(" + expr + "))")
    try:
        r = subprocess.run([NODE, fh.name], capture_output=True, text=True, encoding="utf-8")
    finally:
        os.unlink(fh.name)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "node not installed")
class WarnStepTests(unittest.TestCase):
    def test_power_plant_until_it_has_power_again(self):
        out = "{groups:['powerplants','engines'],power:{weapons:true},hit:1}"
        self.assertEqual(run("go([[0,{}],[1,%s],[2,{power:{weapons:true}}],[3,{}],[3.5,{}],[4.1,{}]])" % out),
                         [None, "power", "power", "power", "power", None])

    def test_stays_when_no_group_has_power(self):    # the game then sends no power block, k2Sys forgets the failure
        self.assertEqual(run("go([[0,{}],[1,{groups:['powerplants'],power:{weapons:true}}],[2,{power:{}}],[60,{power:{}}]])"),
                         [None, "power", "power", "power"])

    def test_everything_out_at_once_after_a_hit(self):
        self.assertEqual(run("go([[0,{}],[1,{power:{},hit:1}],[1.3,{power:{},hit:1}],[1.7,{power:{},hit:2}]])"), [None, None, None, "power"])

    def test_switching_the_ship_off_is_no_failure(self):
        self.assertEqual(run("go([[0,{}],[1,{power:{},hit:99}],[5,{power:{}}]])"), [None, None, None])
        self.assertEqual(run("go([[0,{}],[1,{power:{},hit:1,key:1}],[5,{power:{},hit:5,key:5}]])"), [None, None, None])

    def test_hull_about_to_go(self):
        self.assertEqual(run("go([[0,{hull:70,rate:-3}],[1,{hull:40,rate:-13}],[2,{hull:38,rate:null}],[5,{hull:38}]])"), [None, "hull", "hull", None])

    def test_power_failure_takes_over_from_the_hull(self):
        self.assertEqual(run("(()=>{let S=null;S=warnStep(S,Object.assign({},BASE,{hull:40,rate:-13}),1);S.min=S.ack=true;"
                             "S=warnStep(S,Object.assign({},BASE,{hull:36,rate:-13,groups:['powerplants'],power:{}}),2);return [S.on,S.min,S.ack,S.at]})()"),
                         ["power", False, False, 1])

    def test_on_foot(self):
        p = "{groups:['powerplants'],power:{weapons:true}}"
        foot = "{seat:'foot',ship:null,power:{},hull:null}"
        self.assertEqual(run("go([[0,{}],[1,%s],[2,%s],[500,%s],[1000,%s]])" % (p, foot, foot, foot)), [None, "power", "power", "power", None])
        self.assertEqual(run("go([[0,{hull:40,rate:-13}],[1,%s]])" % foot), ["hull", None])

    def test_back_in_the_seat(self):
        p, foot = "{groups:['powerplants'],power:{weapons:true}}", "{seat:'foot',ship:null,power:{},hull:null}"
        self.assertEqual(run("go([[0,{}],[1,%s],[2,%s],[50,{power:{weapons:true}}],[60,{}],[62,{}]])" % (p, foot)),
                         [None, "power", "power", "power", "power", None])
        self.assertEqual(run("go([[0,{}],[1,%s],[2,%s],[50,{ship:'ORIG_m60'}]])" % (p, foot))[-1], None)

    def test_ends_with_death_loss_and_stream(self):
        p = "{groups:['powerplants'],power:{weapons:true}}"
        self.assertEqual(run("go([[0,{}],[1,%s],[2,{dn:true}]])" % p)[-1], None)
        self.assertEqual(run("go([[0,{}],[1,%s],[2,{seat:'eva',lost:2}]])" % p)[-1], None)
        self.assertEqual(run("go([[0,{lost:-500}],[1,Object.assign({lost:-500},%s)]])" % p)[-1], "power")
        self.assertEqual(run("go([[0,{}],[1,%s],[3,{live:false}],[7,{live:false}]])" % p)[-2:], ["power", None])

    def test_landing_minimizes(self):
        p = "{groups:['powerplants','engines'],power:{weapons:true}%s}"
        self.assertEqual(run("go([[0,{}],[1,%s],[2,%s]])" % (p % "", p % ",landed:true")), [None, "power", "power min ack"])

    def test_directions(self):
        self.assertEqual(run("[warnDir([0,-1,40],[-10.6,-2.4,9]),warnDir([0,0,40],[0,0,39]),warnDir([0,0,0],[2,6,0]),warnDir(null,[1,1,1])]"),
                         ["AFT · LEFT · 33 m", "1 m", "ABOVE · RIGHT · 6 m", None])

    def test_facts(self):
        self.assertEqual(run("[warnFacts({spd:80,vsi:-53,alt:5091,agl:null,hull:34}),warnFacts({spd:80,vsi:-50,alt:900,agl:400,hull:34,left:4.2}),"
                             "warnFacts({spd:112,vsi:null,alt:null,hull:34,press:.98,air:true}),warnFacts({foot:true,press:0,air:false,hull:34}),"
                             "warnFacts({on:'hull',left:4.2,hull:49,spd:14})]"),
                         [[["DESCENT RATE", "53", "m/s"], ["ALTITUDE MSL", "5,091", "m"], ["HULL", "34", "%"]],
                          [["TIME TO IMPACT", "8", "s"], ["ALTITUDE AGL", "400", "m"], ["TIME TO FAILURE", "4", "s"]],
                          [["VELOCITY", "112", "m/s"], ["CABIN AIR", "0.98", "atm"], ["HULL", "34", "%"]],
                          [["CABIN AIR", "NONE", ""], ["HULL AT EXIT", "34", "%"]],
                          [["TIME TO FAILURE", "4", "s"], ["HULL", "49", "%"], ["VELOCITY", "14", "m/s"]]])

    def test_alarm_repeats_until_acknowledged(self):
        js = sc_slate_snd.SND_MODEL_JS
        got = run("(()=>{const S={},o=[];for(let t=0;t<9;t+=.5)o.push(sndStep(S,{mode:'all',crit:['hull'],warn:t<2?'w_hull':t<7?'w_power':null},t));return o.map((c,k)=>c?[k/2,c]:0).filter(Boolean)})()", js)
        self.assertEqual(got, [[0, "w_hull"], [2, "w_power"], [5.5, "w_power"], [7, "stop"]])


class ComponentTests(unittest.TestCase):
    def test_action_is_allowed(self):
        self.assertIn("v_open_all_doors", sc_stats.SLATE_ACTIONS)

    def test_ships_have_components_and_every_model_is_packed(self):
        with open(os.path.join(os.path.dirname(sc_slate.__file__), "sc_components.json"), encoding="utf-8") as fh:
            ships = json.load(fh)["ships"]
        self.assertGreater(len(ships), 250)
        for m in {e["m"] for s in ships.values() for e in s.values() if isinstance(e, dict) and "m" in e}:
            self.assertIsNotNone(sc_slate_meshes.mesh_gz(m), m)

    def test_galaxy(self):
        c = sc_slate_ships.ship_payload("rsi_galaxy")["comp"]
        self.assertEqual([len(c[g]["at"]) for g in ("powerplants", "shield_generators", "coolers", "engines")], [2, 2, 2, 4])
        self.assertLess(c["powerplants"]["at"][0][0], 0)
        self.assertGreater(c["powerplants"]["at"][1][0], 0)

    def test_unknown_ship(self):
        self.assertIsNone(sc_slate_meshes.components("nope"))


if __name__ == "__main__":
    unittest.main()
