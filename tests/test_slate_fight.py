"""MAIN in a fight: the shield's sides, what is broken, when a hit lights up."""

import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sc_slate_fight  # noqa: E402

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "needs node")
class Fight(unittest.TestCase):
    def js(self, expr):
        r = subprocess.run([NODE, "-e", sc_slate_fight.FIGHT_MODEL_JS + "process.stdout.write(JSON.stringify(" + expr + "))"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_a_number_per_side_and_the_weak_one_stands_out(self):
        got = self.js("ftSides({v:{F:91,R:12,B:46,L:0}})")
        self.assertFalse(got["one"])
        self.assertEqual([(s["l"], s["t"], s["c"]) for s in got["sides"]], [("FRONT", "91", 0), ("RIGHT", "12", 2), ("REAR", "46", 1), ("LEFT", "0", 3)])

    def test_one_shield_is_one_number(self):
        self.assertEqual([(s["l"], s["t"], s["c"]) for s in self.js("ftSides({v:{S:100}})")["sides"]], [("SHIELDS", "100", 0)])
        self.assertEqual(self.js("ftSides({v:{S:null}})")["sides"][0]["t"], "\u2014")

    def test_shields_off_and_no_shields(self):
        self.assertEqual(self.js("[ftSides({v:{F:1},off:true}),ftSides({v:{},none:true})].map(x=>[x.off,x.sides[0].t])"), [[True, "OFF"], [True, "NONE"]])

    def test_damage_is_what_is_not_fine_worst_first(self):
        got = self.js("ftDamage({lamp:{thr:'min',wpn:'maj',pwr:'ok',cool:'off',hit:'maj'},groups:[]})")
        self.assertEqual([(q["n"], q["t"], q["c"]) for q in got], [("WEAPONS", "OUT", 2), ("THRUSTERS", "DAMAGED", 1)])
        self.assertEqual(self.js("ftDamage({lamp:{pwr:'ok'},groups:[]})"), [])

    def test_a_failed_power_group_is_out(self):
        self.assertEqual([(q["n"], q["t"]) for q in self.js("ftDamage({lamp:{},groups:['engines','shield_emitters','life_support']})")],
                         [("THRUSTERS", "OUT"), ("SHIELD GEN", "OUT"), ("LIFE SUPPORT", "OUT")])

    def test_missile_first_and_proximity_as_a_line(self):
        self.assertEqual([q["n"] for q in self.js("ftDamage({lamp:{pwr:'maj',prox:'min'},mis:true})")], ["MISSILE", "POWER PLANT", "PROXIMITY"])

    def test_a_hit_lights_once_and_again_when_it_grows(self):
        self.assertEqual(self.js("(()=>{const w={};return [ftHits([{k:'R',t:1000}],w,1010),ftHits([{k:'R',t:1000}],w,1070),ftHits([{k:'R',t:1200},{k:'H',t:1200}],w,1210),ftHits([],w,1300)]})()"),
                         [["R"], [], ["R", "H"], []])

    def test_two_hits_on_one_side_do_not_light_for_ever(self):
        self.assertEqual(self.js("(()=>{const w={},L=[{k:'S',d:46,t:9000},{k:'S',d:3,t:2000}];return [ftHits(L,w,9010),ftHits(L,w,9070),ftHits(L,w,9130)]})()"), [["S"], [], []])

    def test_an_old_hit_stays_dark_when_the_page_opens(self):
        self.assertEqual(self.js("ftHits([{k:'L',t:1000}],{},60000)"), [])

    def test_the_picture_is_drawn_again_when_the_model_arrives_and_not_for_a_new_number(self):
        got = self.js("(()=>{const p={ship:'X',w:700,h:700,d:2,model:false,outline:true},s=v=>ftSides({v:{S:v}}),a=ftKey(p,s(90),[]);"
                      "return [a===ftKey({...p},s(90),[]),a===ftKey({...p,model:true},s(90),[]),a===ftKey(p,s(80),[]),a===ftKey(p,s(40),[])]})()")
        self.assertEqual(got, [True, False, True, False])


if __name__ == "__main__":
    unittest.main()
