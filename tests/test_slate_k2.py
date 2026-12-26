"""Kestrel redesign model (sc_slate_k2.K2_MODEL_JS) runs in Node: alert levels, order, cards, systems knocked out."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_slate_k2  # noqa: E402

NODE = shutil.which("node")
FIX = os.path.join(ROOT, "tests", "fixtures", "telemetry", "power_changes.json")


@unittest.skipUnless(NODE, "node not installed")
class K2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        with open(os.path.join(cls._td.name, "k.js"), "w", encoding="utf-8") as fh:
            fh.write(sc_slate_k2.K2_MODEL_JS)

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def js(self, body):
        src = "const K=require('./k.js');process.stdout.write(JSON.stringify((()=>{" + body + "})()))"
        r = subprocess.run([NODE, "-e", src], cwd=self._td.name, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_levels_with_hysteresis(self):
        got = self.js("const R=K.K2_RULES.hull;let p=0,o=[];for(const v of [80,70,60,35,30,38,41,72,76]){p=K.k2Level(R,v,p);o.push(p)}return o")
        self.assertEqual(got, [0, 1, 1, 2, 2, 2, 1, 1, 0])

    def test_missing_value_is_no_alert(self):
        self.assertEqual(self.js("return [K.k2Level(K.K2_RULES.h2,null,0),K.k2Level(K.K2_RULES.h2,NaN,2)]"), [0, 0])

    def test_galaxy_under_s8_turrets(self):
        # 2026-12-25 at New Hamlet, seconds from the recording: front shield, hull, then the power plant at 41 %
        rows = [(1400.5, 72, 100), (1401.6, 44, 100), (1402.3, 23, 100), (1402.8, 0, 100), (1403.4, 0, 96), (1405.4, 0, 95), (1406.3, 0, 91),
                (1406.5, 0, 89), (1406.9, 0, 81), (1407.9, 0, 54), (1408.7, 0, 41), (1412.0, 0, 39), (1420.0, 0, 36)]
        got = self.js("let S=null;return %s.map(([t,f,h])=>{const r=K.k2Step(S,{seat:'pilot',combat:true,hull:h,shields:(f+298)/4,side:K.k2Side({F:f,R:100,L:99,B:99}),"
                      "sysDown:t>1408.8?5:0},t*1000);S=r.state;return r.cards})" % json.dumps(rows))
        at = dict(zip((r[0] for r in rows), got))
        self.assertEqual(at[1400.5], [])
        self.assertEqual(at[1402.8], ["side"])                  # six seconds before the power went
        self.assertEqual(at[1406.5], ["hull", "side"])          # the hull going fast, still at 89 %
        self.assertEqual(at[1412.0], ["sys", "hull"])
        self.assertEqual(at[1420.0], ["sys", "hull"])

    def test_what_broke(self):
        got = self.js("const all=['engines','sensors','powerplants','shield_generators','life_support'];return [K.k2Broke(all,{sec:4,fall:true,hit:true}),"
                      "K.k2Broke(['sensors'],{sec:2}),K.k2Broke([],{sec:0})]")
        self.assertEqual(got[0], {"head": "POWER PLANT", "text": "NO THRUST · DESCENDING · DAMAGED"})
        self.assertEqual(got[1], {"head": "SENSORS", "text": "POSSIBLE DISTORTION · 2 s"})
        self.assertIsNone(got[2])

    def test_combat_order_quiet_and_two_cards(self):
        got = self.js("const r=K.k2Step(null,{seat:'pilot',combat:true,hull:20,shields:10,hp:100,water:10,food:10,h2:5,qt:5,sysDown:1},0);"
                      "return [r.ctx,r.order,r.cards,r.chips,r.more,r.quiet]")
        self.assertEqual(got[0], "combat")
        self.assertEqual(got[1][:3], ["sys", "hull", "shields"])
        self.assertEqual(got[2], ["sys", "hull"])
        self.assertEqual(got[3], ["sys", "hull", "shields"])
        self.assertEqual(got[4], len(got[1]) - 3)
        self.assertEqual(sorted(got[5]), ["food", "qt", "water"])

    def test_calm_flight_food_card(self):
        got = self.js("const r=K.k2Step(null,{seat:'pilot',combat:false,hull:100,food:12,water:80,h2:70,qt:90},0);return [r.ctx,r.cards,r.lv]")
        self.assertEqual(got, ["calm", ["food"], {"food": 2}])

    def test_shields_off_in_nav_give_no_alert(self):
        got = self.js("return K.k2Step(null,{seat:'pilot',combat:false,hull:100,shields:0,shieldsOff:true},0).lv")
        self.assertEqual(got, {})

    def test_suit_card_only_while_due_and_below_hull(self):
        got = self.js("const a=K.k2Step(null,{seat:'pilot',hull:100,suitLv:1,suitCard:true},0);"
                      "const b=K.k2Step(null,{seat:'pilot',hull:100,suitLv:1,suitCard:false},0);"
                      "const c=K.k2Step(null,{seat:'pilot',hull:20,suitLv:2,suitCard:true},0);"
                      "return [a.cards,a.chips,b.cards,b.chips,c.order]")
        self.assertEqual(got, [["suit"], ["suit"], [], ["suit"], ["hull", "suit"]])

    def test_on_foot_ignores_ship_values(self):
        got = self.js("return K.k2Step(null,{seat:'foot',hull:5,h2:1,hp:25,o2:100,breathable:true},0).cards")
        self.assertEqual(got, ["hp"])

    def test_oxygen_grows_on_a_drop_without_air(self):
        got = self.js("let S=null,r;for(let t=0;t<=30;t++){r=K.k2Step(S,{seat:'eva',o2:100-t*0.1,breathable:false},t*1000);S=r.state}"
                      "const a=r.lv.o2;S=null;for(let t=0;t<=30;t++){r=K.k2Step(S,{seat:'eva',o2:100-t*0.1,breathable:true},t*1000);S=r.state}return [a,r.lv.o2||0]")
        self.assertEqual(got, [1, 0])

    def test_heart_rate_needs_ten_seconds(self):
        got = self.js("let S=null,o=[];for(let t=0;t<=12;t+=3){const r=K.k2Step(S,{seat:'foot',hr:175},t*1000);S=r.state;o.push(r.lv.hr||0)}return o")
        self.assertEqual(got, [0, 0, 0, 0, 2])

    def test_dismissed_card_returns_after_ten_more_points(self):
        got = self.js("let r=K.k2Step(null,{seat:'pilot',combat:true,hull:30},0);K.k2Dismiss(r.state,'hull',30);"
                      "const a=K.k2Step(r.state,{seat:'pilot',combat:true,hull:26},1000).cards;const b=K.k2Step(r.state,{seat:'pilot',combat:true,hull:19},2000).cards;return [a,b]")
        self.assertEqual(got, [[], ["hull"]])

    def test_card_text_only_backed_values(self):
        got = self.js("return [K.k2CardText('qt',8,-0.01),K.k2CardText('hull',30,-2.34),K.k2CardText('food',14,-28/3600),"
                      "K.k2CardText('sys',2,null,{sysText:'SENSORS FAILURE'}),K.k2CardText('h2',8,null)]")
        self.assertEqual(got, ["", "−2.3 %/s · FAILURE IN 13 s", "30 MIN LEFT", "SENSORS FAILURE", ""])

    def test_systems_knocked_out_after_a_hit(self):
        got = self.js("const on={powerplants:true,engines:true,shield_generators:true,shield_emitters:true,weapons:true};let S=null,r;"
                      "r=K.k2Sys(S,{power:on,ann:{},master:'SCM'},0);S=r.state;r=K.k2Sys(S,{power:on,ann:{},hit:true,master:'SCM'},1000);S=r.state;"
                      "const off=Object.assign({},on);delete off.shield_generators;delete off.weapons;"
                      "r=K.k2Sys(S,{power:off,ann:{},master:'SCM'},3000);S=r.state;const a=[r.down,r.sec];"
                      "r=K.k2Sys(S,{power:off,ann:{},master:'SCM'},9000);S=r.state;const b=r.sec;"
                      "r=K.k2Sys(S,{power:on,ann:{},master:'SCM'},10000);return [a,b,r.down]")
        self.assertEqual(got, [[["shields", "weapons"], 1], 6, []])

    def test_systems_silent_without_hit_or_on_nav_switch(self):
        got = self.js("const on={powerplants:true,shield_generators:true,shield_emitters:true,weapons:true};let S=null,r;"
                      "r=K.k2Sys(S,{power:on,master:'SCM'},0);S=r.state;r=K.k2Sys(S,{power:on,hit:true,master:'SCM'},1000);S=r.state;"
                      "const nav={powerplants:true,weapons:true};r=K.k2Sys(S,{power:nav,master:'NAV'},2000);const a=r.down;"
                      "S=null;r=K.k2Sys(S,{power:on,master:'SCM'},0);S=r.state;r=K.k2Sys(S,{power:{powerplants:true},master:'SCM'},9000);return [a,r.down]")
        self.assertEqual(got, [[], []])

    def test_systems_silent_on_every_recorded_power_loss(self):
        shutil.copy(FIX, os.path.join(self._td.name, "fx.json"))
        got = self.js("const F=require('./fx.json');const code={n:'ok',o:'off',m:'min',M:'maj','-':null};let out=[],drops=0;"
                      "for(const rec of F.recs){let S=null,prev=null;for(const [t,bits,an,m,landed] of rec.rows){"
                      "const power={};F.groups.forEach((g,i)=>{if(bits&(1<<i))power[g]=true});const ann={};F.ann.forEach((a,i)=>{const c=code[an[i]];if(c)ann[a]=c});"
                      "if(prev!=null&&(prev&~bits))drops++;prev=bits;"
                      "const r=K.k2Sys(S,{power,ann,hit:ann.hit==='maj',master:m==='-'?null:m,landed:!!landed},t*1000);S=r.state;"
                      "if(r.down.length)out.push([rec.file,t,r.down])}}return [drops,out]")
        self.assertGreater(got[0], 60)
        self.assertEqual(got[1], [])

    def test_gauge_helpers(self):
        got = self.js("return [K.k2SpeedF(145,145,315,950),K.k2SpeedF(315,145,315,950),K.k2SpeedF(2000,145,315,950),K.k2SpeedF(null,145,315,950),"
                      "[K.k2Vsi(4.12),K.k2Vsi(-0.3),K.k2Vsi(-22),K.k2Vsi(10,true),K.k2Vsi(null)],"
                      "[100,74,49,24].map(K.k2Wear),"
                      "[K.k2Gun(['a','S5',true,true]),K.k2Gun(['a','S5',true,false]),K.k2Gun(['a','S5',false,false])]]")
        self.assertEqual(got, [0.35, 0.6, 1, 0, ["+4.1", "0", "−22", "+10.0", "—"],
                               [0, 1, 2, 3], ["ready", "wait", "down"]])

    def test_a_late_distance_does_not_hide_the_stage(self):
        # 2026-12-26: every fifth value 0.3 s old, as when the slow feed answers after the fast one
        got = self.js("const S={b:[],v:[],top:0},D=[];let d=3e10,hid=0,n=0,st=new Set();for(let k=0;k<600;k++){const t=k/20,v=2e8*Math.min(1,t/10,(30-t)/10);d-=v/20;D.push(d);"
                      "const q=K.k2QtSpeed(S,t,k%5===4?D[Math.max(0,k-6)]:d);if(t<1)continue;n++;if(!q.stage)hid++;else st.add(q.stage)}return [hid,[...st]]")
        self.assertEqual(got, [0, ["ACCELERATING", "CRUISE", "DECELERATING"]])

    def test_a_rebuilt_speed_card_gets_its_own_arrow(self):
        # fullscreen rebuilds the card (2026-12-26): the arrow kept from the old one was no longer on the page
        self.assertIn("function k2FlightBuild(el){K2.last={};el._ac=null;", sc_slate_k2.K2_JS)

    def test_quantum_speed_from_the_distance_left(self):
        """10 s up to 200 Mm/s, 10 s cruise, 10 s down, 20 frames a second"""
        got = self.js("const S={b:[],v:[],top:0};let d=5e9,o=[];for(let i=0;i<=600;i++){const t=i/20,"
                      "v=2e8*Math.min(1,t/10,(30-t)/10);d-=v/20;const q=K.k2QtSpeed(S,t,d);"
                      "if([5,100,300,500,596].includes(i))o.push([q.v==null?null:Math.round(q.v/1e6),q.stage])}"
                      "return [o,K.k2QtText(null),K.k2QtText(2.644e8),K.k2QtText(4.93e6),K.k2QtText(161400)]")
        self.assertEqual([x[1] for x in got[0]], [None, "ACCELERATING", "CRUISE", "DECELERATING", "DECELERATING"])
        self.assertEqual(got[0][2][0], 200)
        self.assertEqual(got[1:], [None, ["264", "Mm/s"], ["4.9", "Mm/s"], ["161", "km/s"]])

    def test_ride_top_is_the_measured_one(self):
        self.assertEqual(self.js("return [K.k2RideTop('DRAK_Dragonfly_Pink'),K.k2RideTop('MRAI_Pulse'),K.k2RideTop(null)]"),
                         [89, None, None])

    def test_horizon_logic(self):
        got = self.js("return [[K.hzFpa(190,-108),K.hzFpa(116,51),K.hzFpa(4,-1),K.hzFpa(null,3),K.hzFpa(100,NaN)].map(v=>v==null?null:+v.toFixed(1)),"
                      "[K.hzLadderY(10,100,5),K.hzLadderY(-35,100,5),K.hzLadderY(90,100,5),K.hzLadderY(null,100,5)],"
                      "[K.hzTTG(167,-108),K.hzTTG(15,-0.8),K.hzTTG(400,-2),K.hzTTG(null,-5),K.hzTTG(20,-4)].map(v=>v==null?null:+v.toFixed(2)),"
                      "[K.hzTape(30,true).step,K.hzTape(200,true).step,K.hzTape(7895,false).step],"
                      "[K.hzMode(null),K.hzMode({speed:null}),K.hzMode({speed:149,alt:null}),K.hzMode({speed:190,alt:6073,radarAlt:167}),"
                      "K.hzMode({speed:4,alt:63,radarAlt:15,gear:'DEPLOYED'}),K.hzMode({speed:4,alt:63,radarAlt:15,gear:'RETRACTED'}),"
                      "K.hzMode({speed:116,alt:7895,radarAlt:7890}),K.hzMode({speed:17,alt:2408},'ground'),K.hzMode({speed:40,alt:1890},'gravlev'),K.hzMode({speed:null,alt:null,quantum:{state:'traveling'}})]]")
        self.assertEqual(got, [[-34.6, 26.1, None, None, None], [150, -75, 400, 100], [1.55, None, None, None, 5.0],
                               [5, 10, 100], ["none", "none", "space", "ground", "land", "ground", "sea", "veh", "veh", "space"]])


    def test_helmet_card_on_open_vehicle(self):
        """bad air on an open vehicle without a helmet: a red HELMET card first, none with a helmet"""
        got = self.js("const a=K.k2Step(null,{seat:'pilot',hp:100,helmNeed:true},0),b=K.k2Step(null,{seat:'pilot',hp:100,helmNeed:false},0);"
                      "return [a.cards,a.lv.helm,b.cards,K.k2CardText('helm',null,null,{helmText:'VACUUM'})]")
        self.assertEqual(got, [["helm"], 2, [], "VACUUM"])

    def test_hover_bike_ride_fly_space(self):
        """into flight above 40 m, back under 25 m, space without any height, each change held 1 s"""
        got = self.js("const st={m:null},o=[],F=(g,a)=>({radarAlt:g,alt:a});"
                      "o.push(K.hzBike(st,F(2,null),0));o.push(K.hzBike(st,F(35,900),100));o.push(K.hzBike(st,F(45,900),200));"
                      "o.push(K.hzBike(st,F(45,900),1100));o.push(K.hzBike(st,F(45,900),1250));o.push(K.hzBike(st,F(30,900),2000));"
                      "o.push(K.hzBike(st,F(20,900),2100));o.push(K.hzBike(st,F(30,900),2600));o.push(K.hzBike(st,F(20,900),2700));"
                      "o.push(K.hzBike(st,F(20,900),3800));o.push(K.hzBike(st,F(null,null),3900));o.push(K.hzBike(st,F(null,null),5000));"
                      "o.push(K.hzBike({m:null},F(null,1200),0));o.push(K.hzBike({m:null},F(1e38,null),0));return o")
        self.assertEqual(got, ["ride", "ride", "ride", "ride", "fly", "fly", "fly", "fly", "fly", "ride", "ride", "space",
                               "fly", "space"])


class SuitColumnTests(unittest.TestCase):
    def test_suit_rows_never_collapse(self):
        """auto rows with overflow:hidden cards shrink to nothing in Safari on the iPad"""
        import re
        import sc_slate
        rule = next(r for r in re.findall(r"#k2s\{[^}]*\}", sc_slate.slate_html()) if "container-type" in r)
        self.assertIn("grid-auto-rows:max-content", rule)
        self.assertNotIn("grid-template-rows:auto", rule)


class RebuildTests(unittest.TestCase):
    def test_a_rebuilt_card_is_drawn_again(self):
        """toggling fullscreen on the iPad rebuilds the column at the same size: canvas, classes and rows start empty"""
        import re
        import sc_slate
        html = sc_slate.slate_html()
        self.assertIn("cv!==HZ.cv", html)
        for b in re.findall(r"function k2[A-Za-z]*Build\(el\)\{.{12}", html):
            self.assertIn("K2.last={}", b)


if __name__ == "__main__":
    unittest.main()


class LifeTests(K2Tests):
    """downed, dead, respawn from the two recorded deaths"""
    RUN = ("const run=steps=>{let S=null;const o=[];for(const x of steps){S=K.k2Life(S,Object.assign({live:true,vit:true,hp:100},x));"
           "o.push(S.st)}return o};")

    def test_downed_then_dead_then_back(self):   # 20261222-160306: 66, 10, 0, ACTOR_DOWNED, ACTOR_DEAD 208 s later
        got = self.js(self.RUN + "return run([{now:0,hp:66},{now:3,hp:10},{now:6,hp:0,down:true},{now:7,hp:0},{now:100,hp:0},"
                      "{now:214,hp:0,dead:true},{now:230,vit:false,hp:null},{now:260,hp:100}])")
        self.assertEqual(got, ["ok", "ok", "down", "down", "down", "dead", "dead", "resp"])

    def test_straight_to_dead_and_actor_gone(self):   # 20261224-104623: 100 to 0, ACTOR_DEAD 0.2 s later, block empty 19 s
        got = self.js(self.RUN + "return run([{now:0},{now:1,hp:0},{now:1.2,hp:0,dead:true},{now:20,vit:false,hp:null},"
                      "{now:60,vit:false,hp:null},{now:80,hp:100}])")
        self.assertEqual(got, ["ok", "dead", "dead", "dead", "dead", "resp"])

    def test_backspace_without_any_event_is_dead(self):   # 2026-12-24 15:34 and 23:32: 100 to 0, no event
        got = self.js(self.RUN + "return [run([{now:0},{now:1,hp:0},{now:2,hp:0},{now:20,vit:false,hp:null},{now:25,hp:100}]),"
                      "run([{now:0},{now:1,hp:0},{now:1.5,hp:0,down:true},{now:3,hp:0}]),"      # DOWNED comes a poll later
                      "run([{now:0,hp:60},{now:1,hp:20},{now:2,hp:0},{now:9,hp:0},{now:12,hp:0,dead:true}])]")   # wounded first
        self.assertEqual(got, [["ok", "dead", "dead", "dead", "resp"], ["ok", "dead", "down", "down"],
                               ["ok", "ok", "down", "down", "dead"]])

    def test_backspace_is_named(self):
        run = self.RUN.replace("o.push(S.st)", "o.push(S.self?'self':S.st)")
        got = self.js(run + "return [run([{now:0},{now:1,hp:0,fight:true},{now:2,hp:0},{now:3.1,hp:0},{now:20,vit:false,hp:null},{now:25,hp:100}]),"
                      "run([{now:0},{now:1,hp:0,dead:true},{now:3.5,hp:0}]),"               # the log's notice in the same poll
                      "run([{now:0},{now:1,hp:0},{now:1.2,hp:0,dead:true,ev:true},{now:9,hp:0}]),"    # ACTOR_DEAD: killed
                      "run([{now:0,fight:true},{now:1,hp:0},{now:9,hp:0}]),"
                      "run([{now:0,hp:60},{now:1,hp:0},{now:9,hp:0,dead:true},{now:19,hp:0}])]")      # wounded, downed, dead
        self.assertEqual(got, [["ok", "dead", "dead", "self", "self", "resp"], ["ok", "dead", "self"],
                               ["ok", "dead", "dead", "dead"], ["ok", "dead", "dead"], ["ok", "down", "dead", "dead"]])

    def test_no_false_alarms(self):
        got = self.js(self.RUN + "return [run([{now:0,hp:0},{now:1,hp:0},{now:2,hp:100}]),"           # loading in at 0
                      "run([{now:0},{now:1,live:false,hp:0},{now:2,vit:false,hp:null},{now:9,vit:false,hp:null},{now:12}]),"  # stream drop, no vitals
                      "run([{now:0},{now:5,live:false},{now:300,hp:100}])]")               # relog
        self.assertEqual(got, [["ok", "ok", "ok"], ["ok", "ok", "ok", "ok", "ok"], ["ok", "ok", "ok"]])

    def test_revive_is_no_respawn(self):
        got = self.js(self.RUN + "return run([{now:0},{now:1,hp:0,down:true},{now:30,hp:0},{now:40,hp:25},{now:41,hp:30},{now:42.5,hp:30}])")
        self.assertEqual(got, ["ok", "down", "down", "down", "down", "ok"])

    def test_actor_gone_while_downed_is_dead(self):
        got = self.js(self.RUN + "return run([{now:0},{now:1,hp:0,down:true},{now:10,vit:false,hp:null},{now:16,vit:false,hp:null}])")
        self.assertEqual(got, ["ok", "down", "down", "dead"])

    def test_lost_by_slot(self):
        got = self.js("const b={Armor_Helmet:'h1',Armor_Torso:'c1',wep_stocked_3:'r1',backpack:'bp',magazine_attach_1:'m',Armor_Legs:'Default',weapon_hand_right:'p1'};"
                      "return [K.k2Lost(b,Object.assign({},b)),"
                      "K.k2Lost(b,Object.assign({},b,{wep_stocked_3:null,magazine_attach_1:null,weapon_hand_right:null,wep_sidearm:'p1'})),"
                      "K.k2Lost(b,{Armor_Helmet:'h2'})]")
        self.assertEqual(got, [[], [["wep_stocked_3", "r1"]],   # the pistol from the hand is back in its holster
                               [["Armor_Helmet", "h1"], ["Armor_Torso", "c1"], ["backpack", "bp"], ["weapon_hand_right", "p1"], ["wep_stocked_3", "r1"]]])


class DockLayoutTests(unittest.TestCase):
    def test_single_card_fills_the_dock(self):
        css = sc_slate_k2.K2_CSS
        self.assertNotIn("max-width:62%", css)
        self.assertIn("#k2dock:not(.two):not(.sm) .k2card", css)   # one card: number and text side by side
        self.assertIn("#k2dock.xs .k2card", css)                    # short dock: one row
        self.assertIn("d.classList.toggle('xs',dh<72)", sc_slate_k2.K2_JS)
