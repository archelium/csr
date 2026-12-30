"""The squad on Kestrel: what the rows show, the line on MAIN, the sounds, and that nothing shows without a relay."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_live_files  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_snd  # noqa: E402
import sc_slate_squad as Q  # noqa: E402
import sc_slate_squad_nav as N  # noqa: E402
import sc_sound  # noqa: E402
import sc_squad  # noqa: E402
import sc_squad_marks  # noqa: E402

NODE = shutil.which("node")


def node(expr, model=Q.SQUAD_MODEL_JS):
    src = "const module={exports:{}};" + model + "process.stdout.write(JSON.stringify((()=>{%s})()))" % expr
    r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


ME = "const me={x:600,y:0,z:0,body:'Nyx I',age:1};"
MAN = ("const man=(o,s)=>sqMember(Object.assign({n:1,name:'Morrow',body:'Nyx I',x:600,y:.03,z:.04,age:1,link:'live',shard:'same',"
       "status:s===null?null:Object.assign({st:'up',hp:100,o2:100,injuries:{},mags:[4,1]},s)},o),me,a=>a+'s');")


@unittest.skipUnless(NODE, "node not installed")
class ModelTests(unittest.TestCase):
    def test_the_map_keys_only_fade_for_somebody_right_under_them(self):
        got = node("const b=[330,220,220,50];return [[440,245],[320,245],[900,245],[440,600],[100,100]].map(p=>sqUnder(...p,b))")
        self.assertEqual(got, [True, True, False, False, False])          # far to the right and far below: outside the map

    def test_who_has_no_position(self):
        """no ROUTE in their row, the reason stands there. Not for one on another server or without a link"""
        got = node("const m=q=>sqMember({n:1,name:'A',link:'live',shard:'same',age:0,status:null,...q},null,String).lost;"
                   "return [m({}),m({body:'Nyx I',place:['nyx','Nyx I']}),m({x:1,y:2,z:3,body:'Nyx I'}),m({space:{sys:'nyx',x:1,y:1,z:0}}),m({shard:'other'}),m({link:'lost'})]")
        self.assertEqual(got, [True, True, False, False, False, False])
        self.assertIn("m.lost?'<div class=\"np1 rt1\">NO POSITION</div>'", Q.SQUAD_JS)
        self.assertIn("L.length&&!sqMine()?", Q.SQUAD_JS)

    def test_way_over_ground_bearing_and_height(self):
        w = node("return ['0,.1,0','0,0,.1','0,-.1,0'].map(s=>{const d=s.split(',').map(Number);return sqWay([600,0,0],[600+d[0],d[1],d[2]])}).concat([sqWay([600,0,0],[600.012,0,0])])")
        self.assertEqual([round(x["b"]) for x in w[:3]], [90, 0, 270])         # east, north, west
        self.assertEqual([round(x["m"]) for x in w], [100, 100, 100, 0])
        self.assertEqual(round(w[3]["up"]), 12)

    def test_no_way_without_your_place_or_on_another_body(self):
        self.assertEqual(node("const o={x:600,y:0,z:.1,body:'Nyx I'};return [sqTo(null,o),sqTo({x:600,y:0,z:0,body:'Nyx I',age:61},o),sqTo({x:600,y:0,z:0,body:'Daymar',age:1},o),"
                              "sqTo({x:600,y:0,z:0,body:'Nyx I',age:1},{x:null,body:null})]"), [None] * 4)

    def test_rows(self):
        r = node(ME + MAN + "const L=[man({}),man({},{hp:28}),man({},{st:'down',hp:0}),man({},{injuries:{rl:'min',t:'sev'}}),man({},null),man({link:'stale',age:24}),man({shard:'other'}),"
                 "man({body:'Daymar'}),man({x:600.005}),man({},{hp:null,o2:null,mags:null}),man({link:'lost',age:90},{hp:10})];return L.map(m=>[m.note,m.bad,m.dn,m.way&&Math.round(m.way.m)])")
        self.assertEqual(r, [["", False, False, 50], ["", True, False, 50], ["", False, True, 50], ["TORSO SEVERE", True, False, 50], ["POSITION ONLY", False, False, 50],
                             ["LAST 24s", False, False, 50], ["OTHER SERVER", False, False, None], ["Daymar", False, False, None], ["+5 m", False, False, 50],
                             ["", False, False, 50], ["LAST 90s", False, False, 50]])

    def test_a_ship_glides_and_never_runs_ahead(self):
        r = node("const M=new Map(),o=[],R=[[0,0],[2.5,.1],[5,.2],[7.5,.2]];let i=0;for(let t=0;t<=12;t+=.5){while(i<3&&R[i+1][0]<=t)i++;const p=sqFly(M,'a',{x:600,y:R[i][1],z:0,t:R[i][0]},t);o.push([t,+p.y.toFixed(4),+p.v[1].toFixed(4)])}return o")
        at = {t: y for t, y, _ in r}
        self.assertEqual((at[2.0], at[2.5], at[5.0], at[7.5], at[12.0]), (0, 0, .1, .2, .2))
        self.assertAlmostEqual(at[4.0], .06, places=3)
        self.assertTrue(all(b >= a and b - a <= .021 for a, b in zip([y for _, y, _ in r], [y for _, y, _ in r][1:])))
        self.assertAlmostEqual({t: v for t, _, v in r}[3.0], .04, places=3)

    def test_who_sits_in_one_ship(self):
        def crews(*rows):
            L = [dict({"cls": "A", "role": "crew", "shard": "same", "t": 10, "r": [600, 0, 0], "v": [0, 0, 0]}, n=i, **r) for i, r in enumerate(rows, 1)]
            L = [dict(x, **r) for x, r in zip(L, rows)]
            return [[m["n"] for m in g] for g in node("return sqCrews(%s,c=>({A:30,B:200})[c]||null)" % json.dumps(L))]
        near, far = {"r": [600, .02, 0]}, {"r": [600, .05, 0]}
        self.assertEqual(crews({}, near), [[1, 2]])
        self.assertEqual(crews({}, far), [[1], [2]])
        self.assertEqual(crews({"role": "pilot"}, dict(near, role="pilot")), [[1], [2]])        # two pilots, side by side on the pads
        self.assertEqual(crews({}, dict(near, cls="B")), [[1], [2]])
        self.assertEqual(crews({}, dict(near, shard="other")), [[1], [2]])
        self.assertEqual(crews({"cls": "X"}, dict(near, cls="X")), [[1], [2]])                  # nobody knows how long it is
        # read 2 s apart at 100 m/s: 200 m between the readings, still one ship
        self.assertEqual(crews({"t": 10, "v": [0, .1, 0]}, {"t": 12, "r": [600, .2, 0], "v": [0, .1, 0]}), [[1, 2]])

    def test_ship_and_role_in_the_list(self):
        r = node(ME + MAN + "const n=c=>c.replace('X_',''),f=s=>{const m={n:1,name:'M',body:'Nyx I',x:600,y:0,z:.1,link:'live',shard:'same',age:1,status:s};const q=sqMember(m,me,String,n);return[q.ship,q.note]};return ["
                 "f({st:'up',seat:'seat',ship:'X_Cutlass',role:'pilot',injuries:{}}),f({st:'up',seat:'seat',ship:'X_Cutlass',role:null,injuries:{la:'min'}}),f({st:'up',seat:'foot',ship:null,injuries:{}}),f(null)]")
        self.assertEqual(r, [["X_Cutlass", "Cutlass, Pilot"], ["X_Cutlass", "L ARM MINOR"], [None, ""], [None, "POSITION ONLY"]])

    def test_somebody_far_away_is_at_a_place(self):
        r = node(ME + MAN + "const P=(place,o,s)=>{const m=man(Object.assign({x:null,y:null,z:null,body:null,place},o),s);return[m.note,m.where]};return ["
                 "P(['stanton','microTech','New Babbage']),P(['nyx','Levski'],{shard:'other'}),P(['pyro']),P(['stanton','microTech'],{link:'stale',age:24}),P(null,{shard:'other'}),"
                 "P(['nyx','Nyx I'],{body:'Nyx I',x:600,y:.03,z:.04}),P(['stanton','microTech'],{},{injuries:{t:'sev'}}),P(null)]")
        self.assertEqual(r, [["microTech, New Babbage"] * 2, ["Levski"] * 2, ["Pyro System"] * 2, ["LAST 24s", "microTech"], ["OTHER SERVER", ""], ["", ""], ["microTech"] * 2, ["", ""]])

    def test_who_needs_help_comes_first(self):
        self.assertEqual(node("return sqSort([{n:1},{n:2,bad:true},{n:3,down:true,dn:true},{n:4,dead:true,dn:true},{n:5}]).map(m=>m.n)"), [3, 4, 2, 1, 5])

    def test_the_line_on_main(self):
        r = node("const k=(ref,kind,by,age,o)=>Object.assign({ref,kind,by,age,forYou:false,you:null},o),y={forYou:true},p=L=>{const x=sqLine(L);return x&&[x.k.ref,x.is]};return ["
                 "p([]),p([k('a','loot',0,3),k('b','go',1,9,y)]),p([k('a','loot',0,7),k('b','go',1,9,y)]),p([k('b','go',1,2,{forYou:true,you:'yes'}),k('c','watch',2,40,y)]),"
                 "p([k('d','enemy',2,12),k('e','weapon',3,20)]),p([k('d','loot',2,31)]),p([k('f','go',2,5)]),p([k('g','loot',null,5)])]")
        self.assertEqual(r, [None, ["a", "own"], ["b", "order"], ["c", "order"], ["d", "find"], None, None, None])

    def test_sounds_only_for_what_is_new_and_not_yours(self):
        r = node("const S={},q=(...m)=>({on:true,marks:m}),o={ref:'1',kind:'go',by:1,forYou:true},f={ref:'2',kind:'loot',by:2},c=(...a)=>{const x=sqCue(S,...a);return x&&x.cue+x.key};return ["
                 "c(q(o),0),c(q(o),1),c(q(o,f),2),c(q(o,f),7),c(q(o,f,{ref:'3',kind:'enemy',by:0}),8),c(q(o,f,{ref:'4',kind:'go',by:1,forYou:false}),9),"
                 "c(q({ref:'5',kind:'watch',by:1,forYou:true},f),10),c(q({ref:'6',kind:'ammo',by:1},f),11),c(null,12),c(q(o),13)]")
        self.assertEqual(r, [None, None, "find2", None, None, None, "order5", "order5", None, None])

    def test_the_squad_cues_play_once(self):
        r = node("const S={},o=[];for(let k=0;k<60;k++){const c=sndStep(S,{mode:'all',crit:[],squad:k>4&&k<45?{cue:'order',key:'a'}:null},k/10);if(c)o.push([k,c])}"
                 "return [o,sndStep({},{mode:'off',crit:[],squad:{cue:'find',key:'b'}},1),sndStep({},{mode:'all',pull:true,crit:[],squad:{cue:'find',key:'b'}},1)]", sc_slate_snd.SND_MODEL_JS)
        self.assertEqual(r, [[[5, "order"]], None, "pull"])


@unittest.skipUnless(NODE, "node not installed")
class GridTests(unittest.TestCase):
    """the grid is as wide as the squad needs, nobody within 400 m under the keys"""
    FIT = re.search(r"function sqFit\(.*?\n", N.SQUAD_NAV_JS).group(0)

    def test_everyone_fits_clear_of_the_keys(self):
        squads = [[], [[15, 30], [-20, 17]], [[0, 150]], [[390, -20]], [[5, -210], [80, 90]], [[3000, 3000], [10, 10]]]
        for w, h in ((690, 605), (437, 520), (745, 430), (650, 380)):
            for squad in squads:
                wide = node("return sqFit(%s,%d,%d,32,0)" % (json.dumps(squad), w, h), self.FIT)
                k = w / wide
                self.assertGreaterEqual(wide, 60)
                for x, y in squad:
                    if abs(x) <= 400 and abs(y) <= 400:
                        self.assertLess(abs(x) * k, w / 2 - 40)
                        self.assertLess(h / 2 - 32 + y * k, h - 74 - 30, (w, h, squad))       # the keys are 62 px high from below
                        self.assertGreater(h / 2 - 32 + y * k, 30)

    def test_it_does_not_breathe(self):
        self.assertEqual(node("const a=sqFit([[40,40]],690,605,32,0);return [40,38,42,30].map(d=>sqFit([[d,d]],690,605,32,a)===a).concat([sqFit([[90,90]],690,605,32,a)>a,sqFit([[8,8]],690,605,32,a)<a])", self.FIT),
                         [True] * 4 + [True, True])


class PageTests(unittest.TestCase):
    def test_every_kind_of_marker_and_code_letter_is_known(self):
        kinds = re.search(r"SQ_KIND=\{(.*?)\};", Q.SQUAD_MODEL_JS).group(1)
        self.assertEqual(set(re.findall(r"(\w+):\[", kinds)), set(sc_squad_marks.KINDS))
        nato = re.search(r"SQ_NATO=\{(.*?)\};", Q.SQUAD_MODEL_JS).group(1)
        letters = set(re.findall(r"(\w):'", nato))
        self.assertEqual(letters, set(re.search(r"SQCH=\[\.\.\.'(\w+)'", Q.SQUAD_JS).group(1)))
        self.assertTrue(all(set(sc_squad.new_code().replace("-", "")) <= letters for _ in range(50)))

    def test_the_icons_exist(self):
        have = set(re.findall(r'<symbol id="([\w-]+)"', sc_slate.slate_html() + sc_live_files.built()["/live/main.js"][1].replace('\\"', '"')))
        used = set(re.findall(r"ic\('([\w-]+)'", Q.SQUAD_JS + N.SQUAD_NAV_JS)) | set(re.findall(r"\['([\w]-[\w-]+)','[A-Z]", Q.SQUAD_MODEL_JS))
        self.assertEqual(used - have, set())

    def test_the_model_carries_the_squad_and_null_without_a_relay(self):
        self.assertIn("squad: payload.squad || null", sc_slate.slate_html())

    def test_the_ring_has_every_kind_once(self):
        ring = re.search(r"SQ_RING=\[(.*?)\]", N.SQUAD_NAV_JS).group(1).replace("'", "").split(",")
        self.assertEqual(sorted(ring), sorted(sc_squad_marks.KINDS))

    def test_the_plan_has_what_nav_asks_for(self):
        import sc_slate_plan
        used = set(re.findall(r"\bP\.(\w+)", N.SQUAD_NAV_JS)) - {"S"}
        api = re.search(r"const API=\{(.*?)\};", sc_slate_plan.PLAN_JS, re.S).group(1)
        self.assertEqual({k for k in used if not re.search(rf"\b{k}\b", api)}, set())

    def test_main_js_is_complete(self):
        txt = sc_live_files.built()["/live/main.js"][1]
        self.assertNotIn("/*__SQUAD__*/", txt)
        if NODE:
            r = subprocess.run([NODE, "--check", "-"], input=txt, capture_output=True, text=True, encoding="utf-8", timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr[:400])

    def test_both_sounds_are_soft_and_short(self):
        for cue in ("order", "find"):
            s = sc_sound.tones(cue)
            self.assertLess(len(s) / sc_sound.RATE, 1.2)
            self.assertLess(max(map(abs, s)), 20000)
            self.assertLess(abs(s[-1]), 400)


@unittest.skipUnless(NODE, "node not installed")
class SurfaceMapTests(unittest.TestCase):
    """The planet map shows everybody on that body, not only ships."""
    CODE = N.SQUAD_NAV_JS[N.SQUAD_NAV_JS.index("/* the ships somebody of the squad"):N.SQUAD_NAV_JS.index("/* the arrow of a member's view: degrees from north")]
    WORLD = ("const window={},esc=x=>x,mmss=a=>a+'s',kmT=k=>Math.round(k)+' km',SQA={fly:new Map()},SQW=()=>G,sqAir=m=>m,sqLen=()=>30,seat='';window.K7SHIP={own:()=>null,mark:()=>'<ship/>'};const K7SHIP=window.K7SHIP;"
             "let G={x:600,y:0,z:0,body:'Nyx I',age:1};const SQ=()=>({members:L}),sqM=q=>q.members.map(m=>sqMember(m,G,mmss));")

    def draw(self, members, body="Nyx I", you="[100,100]"):
        base = {"body": "Nyx I", "x": 1, "y": 1, "z": 0, "age": 1, "link": "live", "shard": "same", "look": None, "place": None}
        rows = [{**base, "n": i, "id": str(i), "name": "M%d" % i, "status": {"st": "up", "hp": 100, "injuries": {}}, **m} for i, m in enumerate(members, 1)]
        # x and y are pixels here, z 1 is outside the drawing
        return node(f"return K7SQAIR({json.dumps(body)},p=>p[2]?null:[p[0],p[1]],{you},[],p=>[p[0],p[1],321])",
                    Q.SQUAD_MODEL_JS + f"const L={json.dumps(rows)};" + self.WORLD + self.CODE.replace("window.K7SQAIR=", "const K7SQAIR=window.K7SQAIR="))

    def test_on_foot_with_number_name_and_view(self):
        h = self.draw([{"x": 200, "y": 50, "look": 90}])
        for part in ("translate(200.0 50.0)", ">1</text>", "M1", "rotate(90)"):
            self.assertIn(part, h)
        self.assertNotIn(' opacity=".5"', h)

    def test_an_old_position_is_dim_with_its_age(self):
        h = self.draw([{"x": 200, "y": 50, "link": "stale", "age": 90}])
        self.assertIn('opacity=".5"', h)
        self.assertIn("90s", h)

    def test_outside_the_drawing_they_are_on_the_rim_with_the_distance(self):
        h = self.draw([{"x": 200, "y": 50, "z": 1}])
        self.assertIn("321 km", h)
        self.assertNotIn("M1", h)

    def test_beside_you_only_the_number(self):
        h = self.draw([{"x": 105, "y": 100}])
        self.assertIn(">1</text>", h)
        self.assertNotIn("M1", h)

    def test_two_at_one_place_are_one_mark(self):
        self.assertIn("M1, M2", self.draw([{"x": 200, "y": 50}, {"x": 205, "y": 52}]))

    def test_who_is_not_on_this_body_or_server_is_not_there(self):
        self.assertEqual(self.draw([{"body": "Nyx II"}, {"shard": "other"}, {"x": None, "y": None, "z": None, "body": None}, {"link": "lost", "age": 700}]), "")

    def test_another_body_you_look_at(self):
        self.assertIn("M1", self.draw([{"body": "microTech", "x": 200, "y": 50}], "microTech", "null"))
        ship = {"st": "up", "hp": 100, "injuries": {}, "seat": "seat", "ship": "AEGS_Gladius", "role": "pilot"}
        self.assertIn("<ship/>", self.draw([{"body": "microTech", "x": 200, "y": 50, "status": ship}], "microTech", "null"))


@unittest.skipUnless(NODE, "node not installed")
class StarMapTests(unittest.TestCase):
    MODEL = Q.SQUAD_MODEL_JS + "const " + Q.SQUAD_JS[Q.SQUAD_JS.index("sqRow0=("):Q.SQUAD_JS.index("sqC=m=>")].rstrip().rstrip(",") + ";"
    WORLD = (sc_slate.SLATE_JS[sc_slate.SLATE_JS.index("const STARMAP="):sc_slate.SLATE_JS.index("const SYSN=")]
             + "const lName=n=>n,ent=(s,n)=>(STARMAP[s]||[]).find(r=>r[0]===n);let HERE={sys:'stanton',name:'microTech'},MODEL={log:{}};const hereRow=()=>ent(HERE.sys,HERE.name);")

    def ask(self, expr):
        return node(expr, self.WORLD + self.MODEL)

    def test_where_somebody_is_in_the_system(self):
        r = self.ask("return [{space:{sys:'nyx',x:1,y:2,z:3}},{body:'Daymar'},{place:['stanton','microTech','New Babbage']},{place:['stanton']},{}].map(m=>{const p=sqPoint(m);return p&&[p.sys,p.row,p.fine]})")
        self.assertEqual(r, [["nyx", None, True], ["stanton", "Daymar", False], ["stanton", "New Babbage", False], None, None])

    def test_the_distance_needs_one_system_and_two_places(self):
        r = self.ask("return [sqSpan(sqMe(),sqPoint({body:'Hurston'})),sqSpan(sqMe(),sqPoint({body:'Nyx I'})),sqSpan(sqMe(),sqPoint({body:'microTech'})),sqSpan(sqMe(),null)]")
        self.assertGreater(r[0], 10)
        self.assertEqual(r[1:], [None, None, None])

    def test_your_own_reading_counts_while_it_is_new(self):
        r = self.ask("MODEL.log.server={pos:{x:1,y:2,z:0,age:5}};const a=sqMe();MODEL.log.server.pos.age=90;return [a.p,sqMe().row]")
        self.assertEqual(r, [[1, 2, 0], "microTech"])


if __name__ == "__main__":
    unittest.main()
