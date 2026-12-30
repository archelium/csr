"""The 3D ships: what /api/3d answers, the page's own rules and the unpacking of a piece, the last two in Node."""
import gzip
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT]
import sc_assets  # noqa: E402
import sc_csr_show  # noqa: E402
import sc_csr_show_gl  # noqa: E402
import sc_optics  # noqa: E402
import sc_show  # noqa: E402

NODE = shutil.which("node")
M = {"tag": "showroom-1", "packs": {"p": {"file": "p.bin", "size": 9}}, "items": {"ship": {"aegs_gladius": 0, "aegs_gladius_dunlevy": 0}, "gun": {"g_s1": 1}, "tex": {"ab": 2}},
     "base": {"aegs_gladius_dunlevy": "aegs_gladius"}, "look": {"aegs_gladius_dunlevy": "Paint_D"}, "rest": {"aegs_gladius": {"1": 1}}, "paints": {"aegs_gladius": [["Default", ""], ["Paint_D", "Gladius Dunlevy"]]},
     "blobs": [["p", 0, 4, "x"], ["p", 4, 3, "y"], ["p", 7, 2, "z"]]}


class Answers(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        with mock.patch.object(sc_show, "_manifest", lambda: M):
            self.s = sc_show.setup(self.dir.name)
        self.s._range = lambda pack, first, size: b"SHIPGUNTX"[first:first + size]
        self.s._ok = lambda n, b: len(b) == M["blobs"][n][2]

    def tearDown(self):
        sc_show._STORE = None
        self.dir.cleanup()

    def test_paints_are_known_without_3d(self):
        got = json.loads(sc_show.answer("/api/3d?k=paints&c=aegs_gladius_dunlevy", on=lambda: False)[1])
        self.assertEqual(got, {"base": "aegs_gladius", "look": "Paint_D", "paints": [["Paint_D", "Gladius Dunlevy"]], "pics": []})
        self.assertEqual(json.loads(sc_show.answer("/api/3d?k=paints&c=nothing")[1]), {})
        self.assertEqual(sc_show.paint_tags("aegs_gladius"), ["Default", "Paint_D"])
        self.assertIsNone(sc_show.paint_tags("nothing"))

    def test_a_picture_of_a_paint(self):
        self.assertIsNone(sc_show.paint_picture("aegs_gladius~Paint_D", "480"))      # none made yet
        self.s.m = dict(M, items=dict(M["items"], **{"paint-480": {"aegs_gladius~paint_d": 2}}))
        self.assertEqual(json.loads(sc_show.answer("/api/3d?k=paints&c=aegs_gladius")[1])["pics"], ["Paint_D"])
        self.assertEqual(sc_show.paint_picture("aegs_gladius_dunlevy~Paint_D", "480"), b"TX")      # an edition shares its base ship's
        for key, size in (("aegs_gladius~Paint_D", "1600"), ("aegs_gladius", "480"), ("~", "480"), (None, "480"), ("aegs_gladius~../x", "480")):
            self.assertIsNone(sc_show.paint_picture(key, size))
        self.s._range = lambda *a: (_ for _ in ()).throw(sc_assets.Offline())
        self.s.enabled = lambda: False
        os.remove(self.s.path(2))
        self.assertIsNone(sc_show.paint_picture("aegs_gladius~Paint_D", "480"))      # the page shows the ship's own then

    def test_hand_weapons(self):
        """every skin is a class of its own and shares the model, its picture falls back to the older one"""
        self.s.m = dict(M, items=dict(M["items"], hand={"rifle_01": 1}, **{"hand-480": {"rifle_01_red": 2}}), hand={"rifle_01": [["rifle_01", "Rifle"], ["rifle_01_red", 'Red "Fox" Rifle']]})
        got = self.info("Rifle_01_Red")
        self.assertEqual((got["ship"], got["hand"], got["look"], len(got["paints"]), got["size"]), ("rifle_01", 1, "rifle_01_red", 2, 3))
        self.assertEqual(sc_show.answer("/api/3d?k=hand&c=rifle_01")[:2], (200, b"GUN"))
        self.assertEqual(self.info("aegs_gladius")["ship"], "aegs_gladius")
        self.assertEqual(self.info("rifle_01", on=lambda: False), {})
        g = next(iter(M["items"]["gun"]))
        self.assertEqual([self.info(g.upper())[k] for k in ("ship", "hand", "look", "paints")], [g, "gun", g, []])      # a ship gun by itself
        self.assertEqual(sc_show.hand_picture("rifle_01_RED", "480"), b"TX")
        for c, s in (("rifle_01", "480"), ("rifle_01_red", "960"), ("rifle_01_red", "7"), (None, "480")):
            self.assertIsNone(sc_show.hand_picture(c, s))

    ARMOR = {"": {"m": [[0, 1, 0], [0, 0, 0, 1]]}, "core_1": {"slot": "core", "g": "mf", "skins": [["core_1", "Fox Core"], ["core_1_red", "Fox Core Red"]], "back": {"m": [[0, 2, 0], [0, 0, 0, 1]]}},
             "pack_1": {"slot": "backpack", "g": "m", "skins": [["pack_1", "Fox Backpack"]]}}

    def test_armor(self):
        """a piece knows its model, its bodies and where a backpack hangs"""
        self.s.m = dict(M, items=dict(M["items"], armor={"core_1~m": 1, "core_1~f": 1, "pack_1~m": 2}), armor=self.ARMOR)
        got = self.info("CORE_1_red")
        self.assertEqual((got["ship"], got["armor"], got["look"], got["size"]), ("core_1", "core", "core_1_red", 3))
        self.assertEqual(sc_show.answer("/api/3d?k=armor&c=core_1~f")[:2], (200, b"GUN"))
        got = json.loads(sc_show.answer("/api/3d?k=wear&c=core_1_red,pack_1,nothing")[1])
        self.assertEqual(sorted(got), ["", "core_1_red", "pack_1"])
        self.assertEqual((got["core_1_red"]["id"], got["pack_1"]["back"]), ("core_1", None))
        self.assertEqual(self.info("nothing"), {})

    def test_pieces_of_a_figure(self):
        m = {"": {"m": ["usual m"], "f": ["usual f"]}, "c": {"id": "C", "slot": "core", "g": "mf", "back": {"m": ["on c"]}}, "b": {"id": "B", "slot": "backpack", "g": "m", "back": None}, "h": {"id": "H", "slot": "helmet", "g": "m", "back": None}}
        call = lambda pieces, own, body: node(f"return shPieces({json.dumps(pieces)},{json.dumps(m)},'{own}','{body}')")
        self.assertEqual(call(["c", "h", "b", "gone"], "c", "m"), [["C~m", "c", None], ["H~m", "h", None], ["B~m", "b", ["on c"]]])
        self.assertEqual(call(["c", "h", "b"], "c", "f"), [["C~f", "c", None], ["B~m", "b", ["usual f"]]])      # no female helmet
        self.assertEqual(call(["c", "h"], "h", "f"), [["C~m", "c", None], ["H~m", "h", None]])                  # the page's own piece decides the body
        self.assertEqual(node(f"return [['c','h'],['c'],['gone']].map(L=>shPieces(L,{json.dumps(m)},'c','m',true).map(p=>p[0]))"), [["C~m", "H~m", "body~m", "face~m"], ["C~m", "body~m", "face~m", "hair~m"], []])
        m["u"] = {"id": "U_heavy_suit", "slot": "undersuit", "g": "f", "back": None}
        self.assertEqual(node(f"return [[],['u']].map(L=>shPieces(L,{json.dumps(m)},'x','f',true).map(p=>p[0]))"), [["body~f", "face~f", "hair~f"], ["U_heavy_suit~f", "face~f", "hair~f"]])      # no gear: underwear. An undersuit covers the body
        m["q"] = {"id": "qrt_combat_heavy_helmet_03_01_01", "slot": "helmet", "g": "mf", "back": None}
        self.assertEqual(node(f"return shPieces(['q'],{json.dumps(m)},'q','m',true).map(p=>p[0])")[1:], ["body~m", "neck~m"])
        self.assertEqual(node("const w=(h,...k)=>shStance(h,k.map(x=>[x]));return [w('','a_light_core~m','a_heavy_helmet~m'),w('','a_heavy_arms~m'),w('p','a_heavy_arms~m'),w('a')]"), ["a", "w", "r", "p"])

    def test_every_listed_skin_has_a_model_and_both_pictures(self):
        with open(os.path.join(ROOT, "sc_show.json"), encoding="utf-8") as fh:
            m = json.load(fh)
        self.assertEqual(set(m["hand"]), {k for k in m["items"]["hand"] if not k.startswith("case_")})
        skins = [c for v in m["hand"].values() for c, _ in v]
        self.assertEqual(len(skins), len(set(skins)))
        for size in ("480", "960"):
            self.assertLessEqual(set(skins), set(m["items"]["hand-" + size]))      # ship guns have theirs there too

    def info(self, c, **k):
        return json.loads(sc_show.answer("/api/3d?k=info&c=" + c, **k)[1])

    def test_info(self):
        i = self.info("AEGS_Gladius", running=lambda: True)
        self.assertEqual((i["ship"], i["look"], i["rest"], i["size"], i["here"], i["game"]), ("aegs_gladius", "Default", {"1": 1}, 4, False, True))
        d = self.info("aegs_gladius_dunlevy")
        self.assertEqual((d["look"], d["paints"]), ("Paint_D", [["Paint_D", "Gladius Dunlevy"]]))
        self.assertEqual(self.info("aegs_gladius_new_thing")["ship"], "aegs_gladius")
        self.assertEqual((self.info("aegs_sabre"), self.info("")), ({}, {}))

    def test_pieces(self):
        code, b, _, head = sc_show.answer("/api/3d?k=ship&c=AEGS_Gladius")
        self.assertEqual((code, b, head["Content-Encoding"]), (200, b"SHIP", "gzip"))
        self.assertTrue(self.info("aegs_gladius")["here"])
        self.assertEqual(sc_show.answer("/api/3d?k=gun&c=G_S1")[1], b"GUN")
        self.assertEqual(sc_show.answer("/api/3d?k=tex&c=ab")[1:3], (b"TX", "image/webp"))
        self.assertEqual([sc_show.answer(p)[0] for p in ("/api/3d?k=gun&c=g_s1_x", "/api/3d?k=blobs&c=0", "/api/3d?k=tex&c=../x", "/api/3d")], [404] * 4)

    def test_switched_off(self):
        off = {"on": lambda: False}
        self.assertEqual(self.info("aegs_gladius", **off), {})
        self.assertEqual([sc_show.answer("/api/3d?k=%s" % q, **off)[0] for q in ("ship&c=aegs_gladius", "gun&c=g_s1", "tex&c=ab", "js")], [404] * 4)

    def test_offline(self):
        with mock.patch.object(self.s, "get", side_effect=sc_assets.Offline()):
            self.assertEqual(sc_show.answer("/api/3d?k=ship&c=aegs_gladius")[0], 503)

    def test_why_and_again(self):
        with mock.patch.object(self.s, "get", side_effect=sc_assets.Offline()):
            self.assertEqual(json.loads(sc_show.answer("/api/3d?k=ship&c=aegs_gladius")[1]), {"why": ""})
            with mock.patch.object(self.s, "enabled", lambda: False):
                self.assertEqual(json.loads(sc_show.answer("/api/3d?k=ship&c=aegs_gladius")[1]), {"why": "off"})
            self.s.rest = 1e12
            sc_show.answer("/api/3d?k=ship&c=aegs_gladius")
            self.assertEqual(self.s.rest, 1e12)
            sc_show.answer("/api/3d?k=ship&c=aegs_gladius&again=1")          # Retry doesn't wait out the pause
            self.assertEqual(self.s.rest, 0)

    def test_a_file_that_is_not_there(self):
        with mock.patch.object(self.s, "_range", side_effect=sc_assets.Wrong("no partial answer")) as ask:
            for more, tries in (("", 2), ("", 2), ("&again=1", 4)):
                a = sc_show.answer("/api/3d?k=ship&c=aegs_gladius" + more)
                self.assertEqual((a[0], json.loads(a[1]), ask.call_count), (503, {"why": "gone"}, tries))
            with mock.patch.object(self.s, "enabled", lambda: False):
                self.assertEqual(json.loads(sc_show.answer("/api/3d?k=ship&c=aegs_gladius")[1]), {"why": "off"})
        self.assertIn("W.why==='gone'?'File Not Found':'No Connection'", sc_csr_show.SHOW_JS)

    def test_how_much_is_here(self):
        seen = []

        class Answer:
            status, headers = 206, {"Content-Range": "bytes 0-599999/9"}
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def geturl(self): return "x"
            def read(me, n):
                seen.append(json.loads(sc_show.answer("/api/3d?k=far")[1])["far"])
                return b"x" * n
        s = sc_show.Store({"tag": "t", "packs": {"0": {"file": "f"}}}, self.dir.name, opener=lambda *a: Answer())
        with mock.patch.object(sc_show, "_STORE", s):
            self.assertEqual(len(s._range("0", 0, 600000)), 600000)
            self.assertEqual(json.loads(sc_show.answer("/api/3d?k=far")[1]), {"far": None})
        self.assertEqual(seen, [0, .437, .874])

    def test_without_the_list(self):
        for bad in ({}, {"items": []}):
            with mock.patch.object(sc_show, "_manifest", lambda: bad if isinstance(bad.get("items"), dict) else {}):
                sc_show.setup(self.dir.name)
                self.assertEqual(self.info("aegs_gladius"), {})
                self.assertEqual(sc_show.answer("/api/3d?k=ship&c=aegs_gladius")[0], 404)

    def test_download_all_leaves_them_alone(self):
        self.assertNotEqual(sc_show.FILE, sc_assets.FILE)


class Shipped(unittest.TestCase):
    """The list that comes with CSR."""
    D = sc_show._manifest()

    def test_whole(self):
        n = len(self.D["blobs"])
        self.assertTrue(all(0 <= i < n for rows in self.D["items"].values() for i in rows.values()))
        self.assertTrue(all(b[0] in self.D["packs"] and b[1] + b[2] <= self.D["packs"][b[0]]["size"] and b[2] <= sc_assets.MAX_BLOB for b in self.D["blobs"]))
        self.assertTrue(all(p["size"] < 1000 * 1000 * 1000 for p in self.D["packs"].values()))
        self.assertGreater(len(self.D["items"]["ship"]), 250)

    def test_every_ship_of_the_catalog_has_a_model(self):
        """The game renames records, the Catalog keeps the old names: both have to lead to a model."""
        with open(os.path.join(ROOT, "sc_specs.json"), encoding="utf-8") as fh:
            ships = json.load(fh)["ships"]
        with mock.patch.object(sc_show, "_manifest", lambda: self.D):
            st = sc_show.setup("nowhere")
        self.assertEqual([c for c in ships if not st.ship(c)], [])
        sc_show._STORE = None

    def test_every_ship_starts_in_a_paint_it_has(self):
        with mock.patch.object(sc_show, "_manifest", lambda: self.D):
            st = sc_show.setup("nowhere")
        for c in self.D["items"]["ship"]:
            i = st.ship(c)
            self.assertIn(i["look"], [p[0] for p in i["paints"]] or ["Default"], c)
        sc_show._STORE = None
        self.assertEqual([c for c, L in self.D["paints"].items() if L and L[0][0] != "Default" and c not in self.D["look"]], [])      # no colours in its record: starts in a paint with a name


def node(js, data=None):
    code = "const matchMedia=()=>({matches:false});" + sc_csr_show.SHOW_MODEL_JS + sc_csr_show_gl.SHOW_GL + "const DATA=" + json.dumps(data) + ";process.stdout.write(JSON.stringify((()=>{" + js + "})()))"
    r = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=60)       # too long for a command line
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


def node_later(js):
    """node() for an answer that takes a moment"""
    code = "const matchMedia=()=>({matches:false});" + sc_csr_show.SHOW_MODEL_JS + sc_csr_show_gl.SHOW_GL + ";(async()=>{" + js + "})().then(r=>process.stdout.write(JSON.stringify(r)))"
    r = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode or not r.stdout:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "needs node")
class HullKeepsItsLight(unittest.TestCase):
    """A light on a ship adds its own light where it reaches. It never changes the light of the scene, that made the whole hull darker once."""

    JS = """
    const seen={},P=new Proxy({},{get:(t,k)=>typeof k==='string'?k:undefined}),g=new Proxy({},{get:(t,k)=>typeof k!=='string'?undefined:/^uniform/.test(k)?(n,...v)=>{seen[n]=JSON.stringify(v.map(x=>x&&x.length?[...x]:x))}:k===k.toUpperCase()?1:k==='getUniformLocation'?(p,n)=>n:()=>null});
    const run=set=>{for(const k in seen)delete seen[k];const v=Object.create(Show3D.prototype),mats=['layer','illum','decal','glass'].map(t=>({t,name:t==='illum'?'engine_glow':'hull',diff:[1,1,1],spec:[1,1,1],em:[1,.2,0],gl:.5,op:1,at:0,do:1,so:1,sc:[[1,1,1],[1,1,1],[1,1,1]],B:t==='layer'?[{tint:[1,1,1],spec:[1,1,1],diff:[1,1,1],gl:1,gm:1,uv:1,til:1}]:[],W:[]}));
      const O={J:{mats,draws:mats.map((m,i)=>[i,0,3,0,3,[1,1,0,0]]),lo:[0,0,0],sc:[1,1,1],joints:[],clips:[]},m:Show3D.M4.id(),W:[],two:new Set(),pose:{},pal:null,var:null,key:'x',eng:[{p:[0,0,9],d:[0,0,1],r:1,j:-1,c:[1,.4,0]}]};
      Object.assign(v,{g,obj:[O],tx:new Map(),sc:{n:0,key:[0,1,0],kc:[4,4,4],rim:[0,0,1],rc:[2,2,2]},dg:30,Ln:[0,1,0],lvp:Show3D.M4.id(),push:0,lit:{},t0:0,lamps:[...'hnlebc'].map(k=>[k,-1,[0,0,0],[0,0,-1],.9,[1,1,1],1,9,0]),prog:()=>({p:{},u:P})},set);
      v.act=v.now().A;v.draw(Show3D.M4.id(),[0,0,-50],false,false);return{...seen}};"""

    def test_nothing_of_the_scene_depends_on_a_light(self):
        """Every number the hull is drawn with is the same with lights off, with each light, with all of them and while guns fire. Only the lamps' own numbers differ."""
        got = node(self.JS + """
        const off=run({}),own=new Set(['la[0]','lb[0]','ld[0]','ln','gk','en','ea','ed']),out={};
        for(const [n,set] of [...'hnlebcg'].map(k=>[k,{lit:{[k]:1}}]).concat([['all',{lit:{h:1,n:1,l:1,e:1,b:1,c:1,g:1}}],['fire',{trig:true,hot:1e12,air0:1e12}]])){const on=run(set);out[n]=Object.keys(on).filter(k=>on[k]!==off[k]&&!own.has(k))}
        return {out,has:['Lc','Lc2','amb','mf','L','L2'].filter(k=>k in off),lamps:run({lit:{h:1}}).ln,none:off.ln}""")
        self.assertEqual(got["has"], ["Lc", "Lc2", "amb", "mf", "L", "L2"])
        self.assertEqual((got["none"], got["lamps"]), ("[0]", "[1]"))
        self.assertEqual({k: v for k, v in got["out"].items() if v}, {})

    def test_light_in_the_picture_only_adds(self):
        src = sc_csr_show_gl.SHOW_GL
        self.assertNotRegex(src, r"this\.dim|dusk\(")
        halos = src[src.index("\nhalos("):src.index("/* what the guns need")]
        self.assertEqual(halos.count("g.blendFuncSeparate("), 1)
        self.assertIn("g.blendFuncSeparate(g.ONE,g.ONE_MINUS_SRC_COLOR,g.ONE,g.ONE_MINUS_SRC_ALPHA)", halos)
        fin = src[src.index("this.prog('fin'"):]
        self.assertRegex(fin[:200], r"uniform sampler2D t;uniform float n;vec3 tone\(vec3 c\)")      # one point of the picture, no brightness of the whole


def piece(V, X, head):
    """V: [(p3, j, n2, u2, c4, u2)], X: one list of indexes for each draw, packed the way the bake scripts do it."""
    def zig(d, bits):
        d = (d + (1 << bits - 1)) % (1 << bits) - (1 << bits - 1)
        return ((d << 1) ^ (d >> 63)) & (1 << bits) - 1

    def words(k):
        out = b""
        for c in range(len(V[0][k])):
            col, last = [], 0
            for v in V:
                col.append(zig(v[k][c] - last, 16))
                last = v[k][c]
            out += bytes(x & 255 for x in col) + bytes(x >> 8 for x in col)
        return out
    st = words(0) + words(1)
    for c in range(2):
        last = 0
        for v in V:
            st += bytes([zig(v[2][c] - last, 8)])
            last = v[2][c]
    st += words(3) + b"".join(bytes(v[4][c] for v in V) for c in range(4))
    st += b"".join(bytes(v[5][c] >> s & 255 for v in V) for c in range(2) for s in (0, 8))
    code = []
    for L in X:
        top = 0
        for i in L:
            code.append(top - i)
            top = max(top, i + 1)
    st += b"".join(bytes(x >> s & 255 for x in code) for s in (0, 8, 16, 24))
    h = json.dumps(head).encode()
    h += b" " * (-len(h) % 4)
    return b"SG1\0" + struct.pack("<I", len(h)) + h + st


@unittest.skipUnless(NODE, "needs node")
class Page(unittest.TestCase):
    def test_how_far_a_load_is(self):
        a = node("""const W={ask:1,got:0}, R=[shFar(W)]; W.file=.5; R.push(shFar(W)); W.got=1; W.file=null; R.push(shFar(W)); W.pct=.5; W.ask=9; W.got=4; R.push(shFar(W)); W.pct=1; W.a0=9; W.g0=9; W.got=9; R.push(shFar(W)); W.ask=19; W.got=14; R.push(shFar(W)); W.got=19; R.push(shFar(W));
          const P={part:true,ask:1,got:0}; R.push(shFar(P)); P.file=.8; R.push(shFar(P)); P.ask=8; P.got=2; R.push(shFar(P)); P.got=6; R.push(shFar(P)); return R.map(x=>x==null?x:+x.toFixed(3));""")
        self.assertEqual(a, [None, .2, .4, .6, .8, .9, 1, None, .4, .4, .75])        # never backwards

    def test_what_is_new_on_a_ship(self):
        self.assertEqual(node("return [shNews({a:'x',b:'y'},{a:'x',b:'',c:'z'}),shNews(null,{a:'x'})]"), [[["b", ""], ["c", "z"]], []])

    def test_unpack(self):
        V = [((0, 65535, 7), (0,), (-127, 127), (9, 65000), (1, 2, 3, 255), (0, 700)), ((65535, 0, 300), (3,), (127, -5), (0, 1), (9, 8, 7, 6), (65535, 1)), ((5, 5, 5), (2,), (0, 0), (40000, 2), (0, 0, 0, 0), (3, 4)), ((6, 5, 4), (4095,), (1, -1), (1, 1), (255, 255, 255, 255), (0, 0))]
        head = {"nv": 4, "ni": 6, "draws": [[0, 0, 3, 0, 3, []], [1, 3, 3, 3, 1, []]]}
        got = node("const b=Uint8Array.from(DATA), r=Show3D.unpack(b.buffer), s=new Uint16Array(r.vb), i=new Int8Array(r.vb), u=new Uint8Array(r.vb); return [[0,1,2,3].map(v=>[[...s.slice(v*12,v*12+3)],[s[v*12+3]],[i[v*24+8],i[v*24+9]],[...s.slice(v*12+6,v*12+8)],[...u.slice(v*24+16,v*24+20)],[...s.slice(v*12+10,v*12+12)]]),[...r.ix]]",
                   list(piece(V, [[0, 1, 2], [0, 0, 0]], head)))
        self.assertEqual(got, [json.loads(json.dumps(V)), [0, 1, 2, 3, 3, 3]])

    def test_not_a_model(self):
        self.assertEqual(node("try{ Show3D.unpack(new Uint8Array(40).buffer); }catch(e){ return 'refused'; }"), "refused")

    def test_moving_parts(self):
        clips = [{"kind": k} for k in ("gear", "door", "wings", "gear", "ladder", "other")]
        self.assertEqual(node("return shParts(" + json.dumps(clips) + ",{2:1})"), [["Gear", [0, 3], False], ["Wings", [2], True], ["Doors", [1], False], ["Ladders", [4], False]])
        named = [{"kind": k, "label": n, "off": o} for k, n, o in (("door", "rear_ramp", 0), ("door", "door_left", 0), ("weapon", "missile_bay", 0), ("weapon", "bombdoorleft", 0), ("weapon", "gun_nose_left", 0),
                                                                      ("door", "elevator_door", 1), ("ladder", "ladder_lift", 0), ("turret", "turret", 0), ("other", "computer", 0), ("other", "step_left", 0))]
        self.assertEqual(node("return shParts(" + json.dumps(named) + ",{}).map(p=>p.slice(0,2))"),
                         [["Ramps", [0]], ["Elevators", [6]], ["Doors", [1]], ["Bomb Bay", [3]], ["Missile Bays", [2]], ["Weapons", [4]], ["Turrets", [7]], ["Steps", [9]]])
        self.assertEqual(node("return shParts(undefined,{})"), [])

    def test_the_loadout_page_shows_the_guns(self):
        """guns that fold into the hull are out there, elsewhere they stay in"""
        clips = json.dumps([{"kind": k} for k in ("gear", "weapon", "wings", "weapon")])
        self.assertEqual(node(f"return [shRest({clips},{{2:1}},true),shRest({clips},{{2:1}},false),shRest(undefined,undefined,true)]"), [{"1": 1, "2": 1, "3": 1}, {"2": 1}, {}])

    def test_hovers_until_the_gear_is_out(self):
        import sc_csr_show_gl
        air = re.search(r"^(air\(\)\{.*\})\s*$", sc_csr_show_gl.SHOW_GL, re.M)[1]
        js = "const V={" + air + "},at=(clips,pose)=>{V.obj=[{J:{clips},pose}];return V.air()},G={kind:'gear'},D={kind:'door'};"
        self.assertEqual(node(js + "return [at([D,G],{}),at([D,G],{1:1}),at([D,G],{1:.5}),at([D,G],{0:1}),at([D],{}),at(null,{})]"), [1, 0, .5, 1, 0, 0])

    def test_too_slow(self):
        """the first frame prepares the materials and doesn't count, neither does a single stall"""
        run = "[[0,900,916,932,948,964],[0,900,1300,1700,2100,2500],[0,16,32,832,848,864,880],[0,900,1300,1700]].map(t=>shLag(t))"
        self.assertEqual(node("return " + run), [False, True, False, False])

    def test_the_reflection_goes_first(self):
        """over 50 ms a frame the ground loses its reflection, still over 150 ms without it the picture comes, when 3D started by itself"""
        slow, mid, fine = "[0,900,1300,1700,2100,2500]", "[0,900,980,1060,1140,1220]", "[0,900,916,932,948,964]"
        got = node(f"return [shGive({slow},false,true),shGive({slow},true,true),shGive({slow},true,false),shGive({mid},false,false),shGive({mid},true,true),shGive({fine},false,true)]")
        self.assertEqual(got, ["plain", "picture", "", "plain", "", ""])

    def test_the_light(self):
        """one dark studio: light, edge and mirror world are set once, and the ground can be drawn without the reflection"""
        gl = sc_csr_show_gl.SHOW_GL
        for part in ("KEY=[", "RIM=[", "vec3 env(vec3 d)", "!this.plain", "'gr',QV"):
            self.assertEqual(gl.count(part), 1, part)
        self.assertNotIn("exp(-y*9.)", gl)

    def test_lettering(self):
        """lettering is stored as a blurred field, the letters are its bright core"""
        self.assertEqual(sc_csr_show_gl.SHOW_GL.count("m=clamp(m*.8,.3,.6)"), 1)

    def test_scenes(self):
        """a scene has its own light and surroundings, the studio stays the default"""
        gl = sc_csr_show_gl.SHOW_GL
        self.assertIn("this.sc=SCENES.studio;", gl)
        self.assertIn("SCENES[k]||SCENES.studio", gl)
        for key in node("return SH_SCENES.map(s=>s[0])"):
            self.assertIn(key + ":{n:", gl)
        self.assertEqual(node("return [shScene('space'),shScene(null),shScene('x')]"), ["space", "studio", "studio"])

    def test_lamps(self):
        """every ship's lamps are complete, and only the kinds it has get a button"""
        lamps = sc_show._lamps()
        self.assertGreater(len(lamps), 200)
        for ship, rows in lamps.items():
            for kind, joint, place, way, cone, color, power, reach, beat in rows:
                self.assertIn(kind, "hnlebc", ship)
                self.assertEqual((len(place), len(color)), (3, 3), ship)
                self.assertTrue(way == 0 or len(way) == 3, ship)
                self.assertTrue(beat == 0 or beat[1] + beat[2] > 0, ship)
        self.assertEqual(node("return shLights([['e'],['h'],['h']],true)"), [["h", "Headlights"], ["e", "Emergency Lights"], ["g", "Engine Glow"]])
        self.assertEqual(node("return shLights(null,false)"), [])

    def test_fire(self):
        """every gun knows its muzzles, rhythm, speed and color, every turret its axis and limits"""
        d = json.loads(sc_show.answer("/api/3d?k=fire")[1])
        models = json.loads(sc_show._text("sc_show.json"))["items"]
        self.assertGreater(len(d["guns"]), 150)
        self.assertEqual([c for c in d["guns"] if c not in models["gun"]], [])
        for c, g in d["guns"].items():
            self.assertTrue(g["m"] and all(len(m) == 3 for m in g["m"]), c)
            self.assertTrue(len(g["c"]) == 3 and max(g["c"]) == 1, c)
            if not g.get("b"):
                self.assertTrue(g["s"] > 0 and g["q"] and all(t > 0 and m and max(m) < len(g["m"]) for t, m, _ in g["q"]), c)
        for ship, joints in d["ships"].items():
            self.assertIn(ship, models["ship"])
            for axis, way, low, high, speed in joints.values():
                self.assertTrue(len(axis) == len(way) == 3 and low <= high and speed > 0, ship)

    def test_shot_colors(self):
        """a bolt has the core and the shell of its material, linear. The light around it in the game is another color"""
        g = json.loads(sc_show.answer("/api/3d?k=fire")[1])["guns"]
        self.assertEqual([c for c, v in g.items() if not v.get("rk") and "f" not in v], [])
        hue = lambda c: ["red", "green", "blue"][max(range(3), key=lambda i: g[c]["f"][i])]
        self.assertEqual({c: hue(c) for c in ("glsn_laserrepeater_s2", "klwe_laserrepeater_s3", "asad_distortionrepeater_s1", "mxox_neutroncannon_s1")},
                         {"glsn_laserrepeater_s2": "red", "klwe_laserrepeater_s3": "red", "asad_distortionrepeater_s1": "blue", "mxox_neutroncannon_s1": "blue"})
        self.assertNotIn("green", {hue(c) for c, v in g.items() if "f" in v})
        self.assertNotIn("col*col", sc_csr_show_gl.SHOW_GL)

    def test_a_turret_or_module_is_not_its_ship(self):
        """The page of the Hornet's ball turret showed the whole Hornet."""
        for c, part in (("anvl_hornet_f7cm_mk2_ball_turret", True), ("AEGS_Retaliator_Module_Front_Cargo", True), ("ANVL_Hornet_F7CM_Mk2", False), ("AEGS_Gladius", False), ("RSI_Constellation_Phoenix_Emerald", False)):
            self.assertIs(sc_show._part(c), part, c)

    def test_torpedoes_in_the_nose_of_the_idris(self):
        """The launcher is no stock part: its torpedoes hang there only when a loadout has them"""
        with open(os.path.join(ROOT, "sc_missiles.json"), encoding="utf-8") as fh:
            d = json.load(fh)
        nose = "hardpoint_nose_railgun"
        for ship in ("aegs_idris_p", "aegs_idris_m"):
            self.assertEqual(len([p for p in d["ships"][ship] if p.startswith(nose + "/")]), 20)
        got = node(f"return [null,{{}},{{'{nose}':'klwe_massdriver_s10'}},{{'{nose}':'mrck','{nose}/missile_01_attach':'misl_s12_cs_behr_executor','{nose}/missile_02_attach':''}}].map(G=>shHang(DATA,'aegs_idris_p',G).map(r=>[r[0],r[1]]))", d)
        self.assertEqual(got, [[], [], [], [[nose + "/missile_01_attach", "misl_s12_cs_behr_executor"]]])

    def test_fire_and_launch_come_with_what_is_hung(self):
        src = sc_csr_show.SHOW_JS
        line = next(l for l in src.splitlines() if l.startswith("const shFresh="))
        r = subprocess.run([NODE, "-"], input=line + ";const v=(a,n)=>({armed:()=>a,loaded:()=>n}),h=(...k)=>x=>k.includes(x);process.stdout.write(JSON.stringify([shFresh(v(true,20),h('#shFire')),shFresh(v(true,20),h('#shFire','#shLaunch')),shFresh(v(false,0),h('#shFire')),shFresh(v(false,0),h())]))", capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(json.loads(r.stdout), [True, False, True, False])
        self.assertRegex(src, r"async function shRacks.*shFresh")

    def test_a_module_takes_the_place_of_the_stock_one(self):
        """The stock turret is part of the hull. Another one hides it with its guns and brings places for its own."""
        js = """const O={J:{joints:[{},{}],mounts:[{path:'wing',size:3,joint:-1,p:[0,0,0],q:[0,0,0,1]},{path:'top/l',size:3,joint:1,p:[0,0,0],q:[0,0,0,1]},{path:'top',size:0,stock:'Ball',off:[1],joint:-1,p:[0,1,0],q:[0,0,0,1]},{path:'bay',size:0,stock:'cap',joint:-1,p:[0,0,0],q:[0,0,0,1]}]},v:0};
          const v={obj:[O],v:0,add:async(k,c)=>{if(c==='none')throw Error('none');return{key:c,J:{mounts:c==='pod'?[{path:'x/gun',size:2,joint:-1,p:[1,0,0],q:[0,0,0,1]}]:[]}}},dockPaint:()=>null,need:()=>[],paintOf(){},pose(){},fit(){},wake(){},drop(){}};
          const say=()=>[v.obj.slice(1).map(o=>o.at.path+'='+o.key+(o.at.o===O?'':'^')).sort(),[...O.off||[]],v.lost],go=w=>Show3D.prototype.guns.call(v,w);
          return (async()=>{const R=[];for(const w of [{wing:'a','top/l':'b'},{wing:'a','top/l':'b',top:'ball'},{wing:'a','top/l':'',top:'pod','top/x/gun':'b'},{wing:'a','top/l':'',top:'pod','top/x/gun':'c'},{wing:'a','top/l':'',top:'',bay:''},{wing:'a','top/l':'b',top:'none',bay:'none'},{wing:'a','top/l':'b'}]){await go(w);R.push(say());}return R;})()"""
        stock = [["bay=cap", "top/l=b", "wing=a"], [], []]
        self.assertEqual(node_later(js), [stock, stock, [["bay=cap", "top/x/gun=b^", "top=pod", "wing=a"], [1], []], [["bay=cap", "top/x/gun=c^", "top=pod", "wing=a"], [1], []],
                                          [["wing=a"], [1], []], [["wing=a"], [1], [["top", "none"], ["bay", "none"]]], stock])

    def test_modules_have_models_of_their_own(self):
        """They hang on the ship like guns. The page of a module shows the module, not its ship."""
        with open(os.path.join(ROOT, "sc_show.json"), encoding="utf-8") as fh:
            m = json.load(fh)
        s = sc_show.Store(m, tempfile.gettempdir())
        L = [f"grey_shiv_cosmetic_{p}_{k}" for p in ("front", "back", "rearleft", "rearright") for k in "abc"]
        L += ["argo_mpuv_module_" + k for k in ("1c_cargopod", "1p_passengerpod", "1t_cargogrid")] + ["rsi_aurora_mk2_module_cargo", "rsi_aurora_mk2_module_missile"]
        self.assertEqual([c for c in L if (s.hand(c) or {}).get("hand") != "gun"], [])
        self.assertEqual(m["items"]["ship"]["argo_mpuv_base"], m["items"]["ship"]["argo_mpuv_1t"])

    ACT = """const N=()=>{},g=new Proxy({},{get:()=>N}),V=Object.create(Show3D.prototype);let T=5000;performance.now=()=>T;
      const J=[{name:'root',parent:-1},{name:'bolt',parent:0},{name:'muzzle_flash',parent:0},{name:'muzzle_flash_L',parent:0}];
      const O={J:{joints:J,mats:[],draws:[]},pts:[],m:Show3D.M4.id(),pose:{},key:'w',jt:0};Object.assign(V,{g,obj:[O],dg:1,wake:N,fit:N,tex:N});
      const I=[0,0,0,1],C={bolt:{f:10,e:10,t:{1:[[0],[I],[0,5,10],[[0,1,0],[0,1,.5],[0,1,0]]]}},open:{f:10,e:5,t:{1:[[],[],[0,5],[[0,1,0],[0,3,0]]]}}};
      const arm=m=>{V.acts({o:[0,1,0],j:[[-1,[0,0,0,...I]],[0,[0,1,0,...I]],[0,[0,1,-1,...I]],[0,[.5,1,-1,...I]]],c:C});V.arm2({m,st:{}})},base={n:'Semi',k:'single',rpm:60,pel:1,fx:{},fire:{l:[[['bolt',0,0]]]}};
      const run=s=>{for(let i=0;i<s*20;i++){T+=50;const t=T/1000;V.hands(t,.05);V.acting(t);V.shoot(t,.05)}},bolt=()=>[...O.W[1]].slice(12,15).map(x=>+x.toFixed(2));"""

    def test_a_clip_moves_its_part_and_gives_it_back(self):
        got = node(self.ACT + "arm([base]);const A=[bolt()];V.play('bolt');run(.5);A.push(bolt());run(1);A.push(bolt());V.play('open',{slot:'mode'});run(3);A.push(bolt());return A")
        self.assertEqual(got, [[0, 0, 0], [0, 0, .5], [0, 0, 0], [0, 2, 0]])

    def test_stowed_and_ready(self):
        """A weapon starts ready. Stowed it neither fires nor reloads nor switches, and it comes back to the shape it had."""
        got = node(self.ACT + """C.shut={f:30,e:1,t:{1:[[],[],[0],[[0,1,0]]]}};C.long={f:30,e:1,t:{1:[[],[],[0],[[0,1,2]]]}};C.re={f:10,e:10,t:{2:[[],[],[0,10],[[0,1,-1],[0,1,-1]]]}};
          V.acts({o:[0,1,0],j:[[-1,[0,0,0,...I]],[0,[0,1,0,...I]],[0,[0,1,-1,...I]],[0,[.5,1,-1,...I]]],c:C});V.arm2({m:[base,{...base,n:'B'}],st:{idle:[[['long',0,0]]],stow:[[['shut',0,0]]]},empty:{l:[[['re',0,0]]]}});
          const A=[bolt()];run(1);A.push(V.stow(true)>0,V.stow(true));run(1);A.push(bolt());V.fire(true);run(1);A.push(!!V.trig,V.gun?1:0,V.reload(),V.switch(1));V.stow(false);run(1);A.push(bolt());V.fire(true);A.push(!!V.trig);V.fire(false);A.push(V.reload()>0);run(2);A.push(bolt());return A""")
        self.assertEqual(got, [[0, 0, 2], True, 0, [0, 0, 0], False, 0, 0, 0, [0, 0, 2], True, True, [0, 0, 2]])

    def test_a_shot_brings_the_flash_of_its_mode(self):
        got = node(self.ACT + "arm([{...base,fx:{fl:[['muz',5,5,1,0,.4,.4,.07,1,0,[1,1,1]]],sp:[10,3,20,.2,[1,.5,0]]}}]);V.tex=N;V.fire(true);run(.05);const A=[O.act.fl.length,O.act.fl[0].x.fl[0][0]];V.fire(false);run(1);A.push(O.act.fl.length);return A")
        self.assertEqual(got, [1, "muz", 0])

    def test_one_pull_one_shot_and_every_barrel_in_turn(self):
        self.assertEqual(node(self.ACT + "arm([base]);V.fire(true);run(3);const n=V.gun?[...V.gun.values()][0].n:0;V.fire(false);return n"), 1)
        two = "const m={...base,sm:'%s',seq:[[.2,'muzzle_flash',8],[.2,'muzzle_flash_L',8]]};arm([m]);const A=[];for(let i=0;i<2;i++){V.bolts=[];V.fire(true);run(.05);A.push([V.bolts.length,+V.bolts[0].p[0].toFixed(1)]);run(.5);A.push([...V.gun.values()][0].n);V.fire(false);run(.5)}return A"
        self.assertEqual(node(self.ACT + two % "I"), [[8, 0], 1, [8, .5], 1])          # Individually: one barrel a pull
        self.assertEqual(node(self.ACT + two % "A")[1], 2)                              # Automatically: all of them
        self.assertGreater(node(self.ACT + two % "L")[1], 2)                            # Looping: as long as it is held

    def test_bullet_and_laser_in_turn(self):
        """The Killshot fires both, each with its own ammo."""
        two = "arm([{...base,sm:'L',seq:[[.1,'muzzle_flash',1,{s:600,c:[1,.5,0]}],[.1,'muzzle_flash',1,{s:900,c:[1,0,0]}]]}]);V.fire(true);run(.2);return V.bolts.slice(0,2).map(b=>[b.c,b.v>0])"
        self.assertEqual(node(self.ACT + two), [[[1, .5, 0], True], [[1, 0, 0], True]])

    def test_hot_gun_changes_over_and_opens(self):
        hot = "const m={...base,k:'rapid',rpm:600,ht:10,heat:.4,hot:{...base,k:'beam',hs:50}};arm([m]);V.obj[0].act.g.heat={overheatTemperature:100,coolingPerSecond:25};V.obj[0].act.g.over={l:[[['open',0,0]]]};const A=[];V.fire(true);run(.7);A.push(O.act.hot);run(1.5);A.push(V.trig,O.act.shut>T/1000);return A"
        self.assertEqual(node(self.ACT + hot), [True, False, True])

    HEAT = "V.obj[0].act.g.heat={overheatTemperature:100,coolingPerSecond:10,timeTillCoolingStarts:.5,glow:[500,4],slow:[.8,.2]};"

    def test_a_mode_that_spends_heat(self):
        """Model-K2: a Semi shot costs 40 heat. Auto heats it up, at 40 it is ready, after the shot the view is back in Auto."""
        k2 = "arm([{...base,k:'rapid',rpm:600,ht:5},{...base,k:'single',rpm:200,hc:40}]);" + self.HEAT + "const a=O.act,A=[V.needs(1),V.ready(1),V.ready(0)];V.switch(1);V.fire(true);A.push(!!V.trig,a.h);V.switch(0);V.fire(true);run(.95);V.fire(false);A.push(a.h>=40,V.ready(1));V.switch(1);const h=a.h;V.fire(true);run(.1);V.fire(false);A.push(h-a.h);run(.5);A.push(a.mode);return A"
        self.assertEqual(node(self.ACT + k2), [.4, False, True, False, 0, True, True, 40, 0])

    def test_heat_glow_rises_and_fades(self):
        glow = "arm([{...base,k:'rapid',rpm:600,ht:5}]);" + self.HEAT + "const a=O.act,A=[a.glow];V.fire(true);run(.5);A.push(a.glow);run(.5);A.push(a.glow);V.fire(false);run(1);A.push(a.glow);run(9);A.push(a.glow,a.h);return A"
        a = node(self.ACT + glow)
        self.assertEqual((a[0], a[4], a[5]), (0, 0, 0))
        self.assertTrue(0 < a[1] < a[2] and 0 < a[3] < a[2], a)

    def test_smoke_with_the_heat_and_after_firing(self):
        """A puff with every shot, more of it when hot, one from the vents at the end, and nothing left later."""
        sm = "const L=(w,n)=>['x',5,5,w,0,0,4,.5,.1,.5,.2,.1,5,.5,.3,1,n,1];arm([{...base,k:'rapid',rpm:600,ht:5,fx:{...base.fx,sm:[L('muzzle_flash',1),L('muzzle_flash',[[0,0],[.4,0],[.5,1],[1,1]])],sm2:[L('open',1)]}}]);" + self.HEAT + "const a=O.act,n=q=>a.sm.filter(s=>s.l===q).length,S=a.g.m[0].fx,A=[];V.fire(true);run(.15);A.push(n(S.sm[0])>0,n(S.sm[1]),n(S.sm2[0]));run(1.2);A.push(n(S.sm[1])>0,a.sm.length<=90);V.fire(false);run(.2);A.push(n(S.sm2[0])>0);run(2);A.push(a.sm.length);return A"
        self.assertEqual(node(self.ACT + sm), [True, 0, 0, True, True, True, 0])

    def test_a_beam_of_lightning(self):
        """Parallax: two strands that start at the muzzle, stray more the further they go and jump about, with side arcs. The pictures at the muzzle come again while it fires."""
        js = "arm([{...base,k:'beam',hs:1,fx:{...base.fx,fl:[['x',1,1,0,0,.1,.1,.1,1,0,[1,1,1]]]},bm:[[[.1,.2,1],.01,1,30,20,5,.25],[[.1,.2,1],.02,1,30,20,3,.25]]}]);" + self.HEAT + "const a=O.act,S=[];const draw=()=>{S.length=0;V.bolt(a.g.m[0].bm,[0,0,0],Show3D.M4.id(),4,1,(p,q)=>S.push([...p,...q]))};draw();const first=JSON.stringify(S),off=z=>Math.max(...S.filter(s=>-s[2]>=z&&-s[2]<z+.5).map(s=>Math.hypot(s[0],s[1])));const A=[S.length>380,S.length<900,Math.hypot(...S[0].slice(0,3))<.01,off(0)<off(3)];run(.3);draw();A.push(JSON.stringify(S)!==first);V.fire(true);run(.5);A.push(a.fl.length>0,V.trig);return A"
        self.assertEqual(node(self.ACT + js), [True] * 7)

    def test_sights(self):
        """The lens of a sight: its place from the model, the reticle from the list, the mask is not drawn. A weapon takes the sight it comes with."""
        r = node("""const vb=new ArrayBuffer(24*8),q=new Uint16Array(vb);[[0,0],[65535,0],[0,65535],[65535,65535]].forEach((p,i)=>{q[(i+4)*12]=p[0];q[(i+4)*12+1]=p[1];q[(i+4)*12+3]=3});
          const J=()=>({nv:8,lo:[-1,0,2],sc:[2/65535,1/65535,1],mats:[{t:'layer',name:'body'},{t:'illum',name:'scope_pbr',sh:'scopepbr'},{t:'illum',name:'scope_mask',sh:'scopepbr'}],draws:[[0,0,3,0,4,[1,1,0,0]],[1,3,6,4,4,[1,1,0,0]],[2,9,6,4,4,[1,1,0,0]]]});
          const a=Show3D.sight(J(),'nvtc_optics_tsco_x8_s3',vb),b=Show3D.sight(J(),'lbco_sniper_energy_01',vb),c=Show3D.sight(J(),'behr_rifle_ballistic_01',vb);
          const g=J();g.mats.push({t:'glass',name:'scope_glass',sh:'glasspbr'});Show3D.sight(g,'behr_optics_holo_x1_s1',vb);
          return {t:a.mats.map(m=>m.t),ret:a.mats[1].ret,c:a.sight.c,j:a.sight.j,tube:a.sight.tube,z:a.sight.z.nvtc_optics_tsco_x8_s3_lamp,w:b.sight.z[''],none:c.sight||0,plain:c.mats[1].t,holo:g.sight.tube,film:g.mats[3].film}""")
        self.assertEqual(r["t"], ["layer", "lens", "none"])
        self.assertEqual(r["ret"], sc_optics.OPTICS["nvtc_optics_tsco_x8_s3"]["t"])
        self.assertEqual([round(x, 3) for x in r["c"]], [0, .5, 2])
        self.assertEqual((r["j"], r["tube"], r["z"], r["w"], r["none"], r["plain"], r["holo"], r["film"]), (2, True, [6, 0, 1], [16, 0, 0], 0, "illum", False, 1))

    def test_list_of_sights(self):
        """Every sight that can be bought has its reticle and zoom, and every picture is in the list of files. The range stands where the first aim looks."""
        with open(os.path.join(ROOT, "sc_show.json"), encoding="utf-8") as fh:
            M = json.load(fh)
        for k, L in M["hand"].items():
            if "optics" in k and not k.startswith("weaponmount"):
                self.assertEqual(set(sc_optics.OPTICS[k]["z"]), {c for c, _ in L}, k)
        for k in sc_optics.OPTICS:
            self.assertIn(k, M["hand"])
            self.assertEqual(sc_optics.pictures(k) - set(M["items"]["tex"]), set(), k)
        gl = sc_csr_show_gl.SHOW_GL
        num = lambda t: [float(x) for x in t.split(",")]
        self.assertEqual(num(re.search(r"DIST=\[([^]]+)", gl)[1]), num(re.search(r"Z\[5\]=float\[\]\(([^)]+)", gl)[1]))
        self.assertEqual(num(re.search(r",TX=\[([^]]+)", gl)[1]), num(re.search(r"X\[5\]=float\[\]\(([^)]+)", gl)[1]))

    def test_a_sight_a_weapon_comes_with_can_be_swapped(self):
        """It is a part of the model, so the list of places has to say that it can be taken off. Otherwise Aim looks through the old one."""
        with open(os.path.join(ROOT, "sc_gear.json"), encoding="utf-8") as fh:
            W = json.load(fh)["weapons"]
        own = [k for k, v in sc_optics.OPTICS.items() if isinstance(v, str)]
        self.assertGreater(len(own), 15)
        self.assertEqual([k for k in own if "o" not in W.get(k, {}).get("j", "")], [])

    def test_nearer_and_farther(self):
        """+ goes to the higher zoom, also where the second step is the lower one (Myers: 4x, then 1.5x)"""
        with open(sc_csr_show.__file__, encoding="utf-8") as fh:
            step = re.search(r"^const shStep=.*$", fh.read(), re.M)[0]
        self.assertEqual(node(step + "return [[2,3],[4,1.5],[8]].map(z=>[shStep(z,true),shStep(z,false)])"), [[1, 0], [0, 1], [0, 0]])

    def test_a_mode_can_bring_its_own_way_to_switch(self):
        """The Cambio folds differently on the way to Repair and back. The others have one movement for all modes, or none."""
        got = node("""const V=Object.create(Show3D.prototype),run=(m,sw)=>{const L=[];Object.assign(V,{obj:[{act:{mode:0,g:{m,sw}}}],fire(){},pose1(){},seq(l){L.push(l);return 1.5}});return [V.switch(1),L]};
          return [run([{sw:'a'},{sw:'b'}],{l:'x'}),run([{},{}],{l:'x'}),run([{},{}],null)]""")
        self.assertEqual(got, [[1.5, ["b"]], [.7, ["x"]], [.7, []]])

    def test_one_picture_at_a_time(self):
        """A movement that starts inside a picture asks for the next one itself. Two requests once doubled with every picture: 2,000 a second while reloading.
        And a fast screen gets about 60 a second."""
        got = node("""let q=[],clock=1000;globalThis.requestAnimationFrame=f=>{q.push(f);return q.length};performance.now=()=>clock;let drawn=0;const V=Object.create(Show3D.prototype);
          Object.assign(V,{obj:[{J:{},pose:{},act:1}],still:0,hands(){},acting(){this.raf||(this.raf=requestAnimationFrame(()=>this.tick()));return true},shoot(){},fly(){},now:()=>({sig:'',next:1e9}),sig:'',frame(){drawn++},hot:0,air0:0});
          V.tick();const ask=[];for(let i=0;i<240;i++){clock+=1000/240;const now=q;q=[];now.forEach(f=>f());ask.push(q.length)}return [Math.max(...ask),drawn]""")
        self.assertEqual(got[0], 1)
        self.assertTrue(55 <= got[1] <= 65, got)

    def test_magazine_leaves_and_ready_stays(self):
        """A reload whose clip holds the magazine still lets it slide out. A state that loops, like the open Scourge, stays until the next state."""
        got = node("""globalThis.requestAnimationFrame=()=>1;const V=Object.create(Show3D.prototype),C=v=>({f:30,e:60,t:{0:[[0],[[0,0,0,1]],[0,60],v]}}),run=(v,key)=>{const a={L:[],D:{c:{r:C(v)}},g:{empty:{l:[[['r',0,0]]]},m:[]},b:n=>n==='magattach'?0:-1};Object.assign(V,{obj:[{key,act:a}],fire(){},wake(){}});V.reload();return !!a.mag};
          const a={L:[],D:{c:{i:C([[0,0,0]])}}};Object.assign(V,{obj:[{key:'x',act:a}],wake(){}});V.seq([[['i',0,0,1]]],{slot:'idle'});const stays=!a.L[0].off;a.L=[];V.seq([[['i',0,0,1]]]);
          return [run([[0,0,0],[0,0,0]],'p8'),run([[0,0,0],[0,-.2,0]],'p4'),stays,!!a.L[0].off]""")
        self.assertEqual(got, [True, False, True, True])

    def test_labels_of_armor(self):
        """Where a label sits is in the color bytes of the older files: the star on the forehead of the G-2. A triangle parked on one spot of the sheet shows none. Bare metal without a tint is not black."""
        js = "const n=6,b=new ArrayBuffer(n*24),B=new Uint8Array(b),D=new DataView(b);[[227,165,160,255],[227,165,160,255],[227,165,160,255],[140,210,221,255],[16,3,215,255],[6,82,207,255]].forEach((c,i)=>{B.set(c,i*24+16);D.setUint16(i*24,i%3*600,true);D.setUint16(i*24+2,i%3===1?900:0,true)});const J=Show3D.labels({nv:n,sc:[5e-5,5e-5,5e-5],draws:[[0,0,6,0,6,[1,1,0,0]]],mats:[{B:[{mode:2,pal:0,tint:[0,0,0]},{mode:2,pal:1,tint:[0,0,0]},{mode:0,pal:0,tint:[0,0,0]}]},0]},b,[0,1,2,3,4,5]),s=J.draws[0][5],at=i=>[0,1].map(k=>{const v=D.getUint16(i*24+20+k*2,true)/65535*s[4+k]+s[6+k];return +(((v%1)+1)%1).toFixed(3)});return [s.length,at(0),at(3),at(4),[0,1,2,3,4,5].map(i=>B[i*24+19]),B[16],J.mats[0].B.map(l=>l.tint[0]),J.l2]"
        self.assertEqual(node(js), [8, [.01, .972], [.966, .137], [.859, .266], [0, 0, 0, 255, 255, 255], 255, [1, 0, 0], 1])

    def test_what_every_weapon_does_is_complete(self):
        with open(os.path.join(ROOT, "sc_show.json"), encoding="utf-8") as fh:
            m = json.load(fh)
        s = sc_show.Store(m, tempfile.gettempdir())
        self.assertGreater(len(m["items"]["act"]), 80)
        self.assertEqual([k for k in m["items"]["act"] if k not in m["items"]["hand"] or not s.hand(m["hand"][k][0][0])["act"]], [])
        self.assertEqual(s.hand("klwe_ubarrel_flsh_s1")["act"], 0)

    def test_matte_metal_only_where_a_skin_asks(self):
        """The front of the K2 Metallic Gray is matte and darker than its body in the game. As a rule for every skin like it gold turned brown."""
        self.assertIn("q&&q.m?-1:0", sc_csr_show_gl.SHOW_GL)
        self.assertIn("if(bp.z<-.5)mq_=", sc_csr_show_gl.SHOW_GL)

    def test_a_palette_leaves_the_shine_of_paint_alone(self):
        """Seen in the game: a palette tints the shine of bare metal only, painted layers keep their own. Delta Camo was pink without this"""
        self.assertIn("q&&l.mode!==1?q.s", sc_csr_show_gl.SHOW_GL)
        self.assertIn("pe(l.pal)?pe(l.pal).s", sc_csr_show_gl.SHOW_GL)

    def test_empty_missile_slots_have_a_place(self):
        """nothing hangs there until a loadout puts something in"""
        with open(os.path.join(ROOT, "sc_missiles.json"), encoding="utf-8") as f:
            d = json.load(f)
        with open(os.path.join(ROOT, "sc_specs.json"), encoding="utf-8") as f:
            ships = json.load(f)["ships"]
        for c in ("aegs_eclipse", "anvl_gladiator"):
            for slot in [p[0] for p in ships[c]["load"] if not p[1] and p[5] == "missile"]:
                self.assertEqual(d["ships"][c][slot][0], -1, slot)
        got = node("const D={classes:['a'],ships:{x:{'r/1':[-1,0,0,0,0,0,0,1,-1,0]}}}; return [shHang(D,'x',null).length,shHang(D,'x',{'r/1':''}).length,shHang(D,'x',{'r/1':'b'}).map(r=>r[1])]")
        self.assertEqual(got, [0, 0, ["b"]])

    def test_docked_ships_are_listed(self):
        """tools rewrite sc_missiles.json, the docked ships in it must stay"""
        with open(os.path.join(ROOT, "sc_missiles.json"), encoding="utf-8") as f:
            self.assertTrue(json.load(f).get("dock"))

    def test_medivac_white_triage_red(self):
        """the Apollo Medivac starts in its own white paint, the Triage in the red one, each with its own pictures. Only the Medivac Ursa is drawn as one"""
        m = sc_show._manifest()
        with open(os.path.join(ROOT, "sc_assets.json"), encoding="utf-8") as f:
            pics = json.load(f)["items"]
        self.assertEqual(m["look"].get("rsi_apollo_triage", "Default"), "Default")
        for c in ("rsi_apollo_medivac", *("rsi_apollo_medivac_tier_%d" % i for i in (1, 2, 3))):
            self.assertEqual(m["look"].get(c, "").lower(), "own_rsi_apollo_medivac" if not c[-1].isdigit() else "own_" + c, c)
        for size in ("ship-480", "ship-1600"):
            self.assertNotEqual(pics[size]["rsi_apollo_medivac"], pics[size]["rsi_apollo_triage"])
        for c in ("rsi_ursa_rover", "rsi_ursa_rover_emerald", "rsi_ursa_rover_prison", "rsi_ursa_rover_survey"):
            self.assertEqual(m["base"].get(c, c), "rsi_ursa_rover", c)
            self.assertNotEqual(m["items"]["ship"][c], m["items"]["ship"]["rsi_ursa_medivac"], c)
            self.assertNotEqual(pics["ship-480"][c], pics["ship-480"]["rsi_ursa_medivac"], c)

    def test_guns_that_wear_the_ships_paint(self):
        """a gun that has the paint of the ship puts it on, any other keeps its one look"""
        got = node("const f=Show3D.prototype.dockPaint, A={J:{paints:[{tag:'Default'},{tag:'Red'}]}}, B={J:{paints:[{tag:'Default'}]}}; return [f(A,{tag:'Red'}).tag,f(A,{tag:'Blue'}).tag,f(B,{tag:'Red'}).tag,f(A,null).tag]")
        self.assertEqual(got, ["Red", "Default", "Default", "Default"])

    def test_turrets_come_out(self):
        """both turrets of the Constellation have a button of their own, folded in on the ship's page and out in Loadouts"""
        got = node("const C=[{kind:'weapon',label:'gunbaydoortop'},{kind:'weapon',label:'gunbay_base_upper'},{kind:'weapon',label:'missiletop'},{kind:'other',label:'refuel_arm'}]; return [shParts(C,{}),shRest(C,{},false),shRest(C,{},true)]")
        self.assertEqual(got, [[["Turret Bays", [0, 1], False], ["Missile Bays", [2], False], ["Refueling Arm", [3], False]], {}, {"0": 1, "1": 1, "2": 1}])

    def test_camera(self):
        """Right button, middle button, Shift or Move shift the model, the left one turns it. It can't leave the view, and its home has no shift."""
        got = node("return [[{button:0},0],[{button:2},0],[{button:1},0],[{button:0,shiftKey:true},0],[{button:0},true]].map(([e,p])=>shDrag(e,p))")
        self.assertEqual(got, ["turn", "pan", "pan", "pan", "pan"])
        got = node("const V=Object.create(Show3D.prototype); Object.assign(V,{dg:20,v:{zoom:1},wake(){},cv:{clientHeight:500},base:10,cam:{ty:10}}); V.pan(50,-25); const a={...V.v}; V.pan(1e5,1e5); return [a.px,a.py,V.v.px,V.v.py,shZoom(8,2),shZoom(1,.1)]")
        self.assertEqual(got, [-2, -1, -14, 14, 9, .6])
        self.assertIn("cx=A?0:(s.a[0]+s.b[0])/2", sc_csr_show_gl.SHOW_GL)
        self.assertRegex(sc_csr_show_gl.SHOW_GL, r"\+\(v\.px\|\|0\).{0,40}\+\(v\.py\|\|0\)")

    FIRE = "const V=Object.create(Show3D.prototype), I=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]; Object.assign(V,{dg:20,v:{},wake(){},pose(O){ O.W=O.J.joints.map(()=>I); },obj:[{key:'S',J:{joints:[{parent:-1,pivot:[0,0,0],clip:0,q:[[0,0,0,1],[0,0,0,1]]}],clips:[{kind:'turret'}]},W:[I],pose:{},m:I},{key:'G',J:{joints:[]},W:[],pose:{},m:I}]});"

    def test_a_tap_is_one_shot_and_holding_keeps_the_rhythm(self):
        arms = {"guns": {"g": {"m": [[0, 0, -1], [1, 0, -1]], "q": [[.1, [0], 1], [.1, [1], 1]], "s": 1000, "c": [1, 0, 0], "w": .1}}, "ships": {}}
        run = self.FIRE + "V.arm(" + json.dumps(arms) + ");const t=performance.now()/1000+.01;"
        self.assertEqual(node(run + "V.fire(true);V.fire(false);V.shoot(t,.01);V.shoot(t+.3,.01);const G=[...V.gun.values()][0];return [V.armed(),G.n,V.bolts.map(b=>b.p[0])]"), [True, 1, [0]])
        self.assertEqual(node(run + "V.fire(true);let n=0;for(let i=0;i<=20;i++){V.shoot(t+i*.05,.05)}const G=[...V.gun.values()][0];return [G.n>=10&&G.n<=11,G.i]")[0], True)

    def test_a_turret_turns_to_the_mouse_within_its_limits(self):
        for low, high, want in ((-180, 180, -90), (-30, 30, -30)):
            arms = {"guns": {"g": {"m": [[0, 0, -1]], "q": [[9, [0], 1]], "s": 1, "c": [1, 0, 0]}}, "ships": {"s": {"0": [[0, 1, 0], [0, 0, -1], low, high, 60]}}}
            got = node(self.FIRE + "V.arm(" + json.dumps(arms) + ");V.fire(true);V.tgt=[50,0,0];const A=[];for(let i=0;i<40;i++){V.swing(.05);A.push(V.obj[0].aim[0])}V.fire(false);for(let i=0;i<40;i++)V.swing(.05);return [A[0],A[39],V.obj[0].aim]")
            self.assertEqual((abs(got[0]), round(got[1]), got[2]), (3, want, None))

    def test_places_for_weapons(self):
        """sc_gear.json fits the lists: every armor and weapon in it has a model, frames are complete, both bodies have every stance"""
        d, m = json.loads(sc_show.answer("/api/3d?k=gear")[1]), json.loads(sc_show._text("sc_show.json"))["items"]
        self.assertEqual([k for k in d["armor"] if k not in m["armor"]], [])
        self.assertEqual([k for k in d["weapons"] if k not in m["hand"]], [])
        self.assertTrue(all(len(f) == 7 for v in d["armor"].values() for f in v.values()))
        self.assertTrue(all(len(v["c"]) == 3 and all(len(v[k]) == 7 for k in "lroub" if k in v) for v in d["weapons"].values()))
        self.assertEqual({k: sorted(v) for k, v in d["poses"].items()}, {k: ["f", "m"] for k in "aprw"})

    ID = [0, 0, 0, 0, 0, 0, 1]

    def test_carried_guns_face_the_way_the_game_hangs_them(self):
        """The game names the side of a weapon that meets the body: left for primary and sidearm, right for the secondary. Swapped, rifles and the medical gun hung the wrong way round."""
        got = node("""const G=JSON.parse(require('fs').readFileSync('sc_gear.json','utf8')), R={p:[],s:[],a:[]}, W=['behr_rifle_ballistic_01','klwe_sniper_energy_01','volt_smg_energy_01','behr_pistol_ballistic_01','crlf_medgun_01'];
          const tr=(p,q)=>{ q=q||[0,0,0,1]; const [x,y,z,w]=q; return [1-2*(y*y+z*z),2*(x*y+z*w),2*(x*z-y*w),0,2*(x*y-z*w),1-2*(x*x+z*z),2*(y*z+x*w),0,2*(x*z+y*w),2*(y*z-x*w),1-2*(x*x+y*y),0,...p,1]; };
          const mul=(a,b)=>{ const o=Array(16).fill(0); for(let c=0;c<4;c++) for(let r=0;r<4;r++) for(let k=0;k<4;k++) o[c*4+r]+=a[k*4+r]*b[c*4+k]; return o; }, M4={trs:tr,mul,id:()=>tr([0,0,0])};
          for(const [id,f] of Object.entries(G.armor)) for(const s in f) if(s==='a'||f[s][2]>0) for(const w of W) for(const c of shCarry([[id,'x',null]],{x:{slot:s==='a'?'legs':'core'}},G,[{slot:s,model:w,skin:w}],id.slice(-1),'',M4)) R[s].push(c[3].m[6]);
          return Object.values(R).map(L=>[L.length,Math.min(...L),Math.max(...L)]);""")
        for name, (count, low, high) in zip(("primary", "secondary", "sidearm"), got):      # z of the weapon's top: below 0 is to the front. A place in front of the body's middle belongs to a backpack that is turned later
            self.assertGreater(count, 500, name)
            self.assertLess(high, .1 if name != "sidearm" else -.5, name)

    def test_weapons_on_a_figure(self):
        """the primary hangs on the backpack when that has a place, a held one is in the hand, one without a place is left out"""
        G = {"armor": {"C~m": {"p": [1, 0, 0] + self.ID[3:]}, "B~m": {"p": [5, 0, 0] + self.ID[3:]}}, "hand": {"r": {"m": [9, 0, 0] + self.ID[3:]}},
             "weapons": {"W": {"c": [0, 0, 2], "l": [0, 1, 0] + self.ID[3:], "r": self.ID, "o": [0, 3, 0] + self.ID[3:], "j": "o"}, "S": {"c": [0, 0, 1]}}}
        M = {"c": {"slot": "core"}, "b": {"slot": "backpack"}}
        run = lambda pieces, hold: node(f"return shCarry({json.dumps(pieces)},{json.dumps(M)},{json.dumps(G)},[{{slot:'p',model:'W',skin:'w',att:[{{slot:'o',model:'S',skin:'s'}}],own:{{o:'x'}}}},{{slot:'s',model:'W',skin:'w'}}],'m','{hold}',Show3D.M4).map(e=>[e[0],e[3].slot,e[3].m?[...e[3].m].slice(12,15):e[3].on,e[3].hide||null])")
        core, pack = ["C~m", "c", None], ["B~m", "b", [[0, 10, 0], [0, 0, 0, 1]]]
        self.assertEqual(run([core], ""), [["W", "p", [1, -1, 2], ["o"]], ["S", "p/o", ["p", [0, 3, -1] + self.ID[3:]], None]])
        self.assertEqual(run([core, pack], "")[0][2], [5, 9, 2])
        self.assertEqual(run([core], "p")[0][2], [9, 0, 2])

    def test_an_own_attachment_stays_until_another_is_picked(self):
        W = json.dumps({"c": [0, 0, 0], "o": self.ID, "j": "o"})
        run = lambda c: node(f"return shFit({W},{{own:{{o:'x'}},att:{json.dumps([{'slot': 'o', 'model': 'S', 'skin': c}] if c else [])}}},{{weapons:{{S:{{c:[0,0,0]}}}}}})")
        self.assertEqual([[len(r["on"]), r["hide"]] for r in map(run, ("x", "y", ""))], [[0, []], [1, ["o"]], [0, ["o"]]])

    def test_a_piece_with_bones(self):
        V = [((1, 2, 3), (0,), (0, 0), (0, 0), (0, 0, 0, 0), (0, 0)), ((4, 5, 6), (0,), (0, 0), (0, 0), (0, 0, 0, 0), (0, 0))]
        body = list(piece(V, [[0, 1, 0]], {"nv": 2, "ni": 3, "skin": 1, "draws": [[0, 0, 3, 0, 2, []]]})) + [7, 8, 0, 0, 0, 0, 0, 0, 255, 200, 0, 55, 0, 0, 0, 0]
        self.assertEqual(node("return [...Show3D.unpack(Uint8Array.from(DATA).buffer).sb]", body), [7, 0, 0, 0, 255, 0, 0, 0, 8, 0, 0, 0, 200, 55, 0, 0])

    def test_where_missiles_hang(self):
        """every place is a slot of the Catalog's ship with the same part, every part has a model and a middle"""
        d, m = json.loads(sc_show.answer("/api/3d?k=missiles")[1]), json.loads(sc_show._text("sc_show.json"))
        model = {c: k for k, v in m["hand"].items() for c, _ in v}
        with open(os.path.join(ROOT, "sc_specs.json"), encoding="utf-8") as fh:
            ships = json.load(fh)["ships"]
        self.assertGreater(len(d["ships"]), 130)
        self.assertEqual([c for c in d["classes"] if model.get(c) not in d["c"]], [])
        for ship, rows in d["ships"].items():
            load = {p[0]: p[1] for p in ships.get(ship, {}).get("load", [])}
            for path, r in rows.items():
                self.assertEqual(len(r), 10)
                self.assertIn(load.get(path, d["classes"][r[0]]), d["classes"][r[0]], ship)

    def test_missiles_follow_the_loadout(self):
        D = {"classes": ["m1", "rack"], "ships": {"s": {"a": [1] + self.ID + [-1, 1], "a/1": [0] + self.ID + [-1, 0], "b/1": [0] + self.ID + [-1, 0]}}}
        run = lambda g: node(f"return shHang({json.dumps(D)},'s',{json.dumps(g)}).map(r=>r.slice(0,2))")
        self.assertEqual(run(None), [["a", "rack"], ["a/1", "m1"], ["b/1", "m1"]])
        self.assertEqual(run({"a": "rack", "a/1": "m2", "b/1": ""}), [["a", "rack"], ["a/1", "m2"]])
        self.assertEqual(run({"a": "other", "a/1": "m1", "b/1": "m1"}), [["b/1", "m1"]])      # another rack has places of its own

    def test_a_missile_flies_to_its_target_and_the_racks_fill_again(self):
        got = node(self.FIRE.replace("const V=", "let T=100;performance.now=()=>T*1000;const V=") + '''V.c=[0,0,0];V.obj.push({key:'M',pose:{},J:{joints:[],lo:[0,0,-1],hi:[0,0,1]},many:[1,2].map(i=>({path:'p'+i,at:I,at0:[i,0,0],joint:-1,rack:0,how:[800,.3,90],len:2}))});
            const n=()=>V.obj[2].many.filter(m=>!m.gone).length,A=[V.loaded(),V.launch(),V.launch(),V.launch()];let boom=0;for(let i=0;i<400&&n();i++){T+=.02;V.fly(T,.02);boom=Math.max(boom,V.booms.length)}A.push(n(),boom>0,V.flying().length);for(let i=0;i<300;i++){T+=.02;V.fly(T,.02)}return [...A,n(),V.fly(T,.02)]''')
        self.assertEqual(got, [2, True, True, False, 0, True, 0, 2, False])

    def test_metal_of_a_livery(self):
        """a livery's own metal keeps its reflection, its diffuse color is black there"""
        gl = sc_csr_show_gl.SHOW_GL
        for part in ("b.mode===2?q?2:1:q&&q.m?-1:0", "w.mode===2?pe(w.pal)?2:1:0", "F=bp.z>1.5?bs:bt*bs", "s=wp.z>1.5?ws:ws*wt"):
            self.assertEqual(gl.count(part), 1, part)

    def test_paint_names(self):
        L = [["Paint_B", "Gladius Solar Winds Livery"], ["Default", ""], ["Paint_A", "Gladius Dunlevy"], ["Paint_C", "Zeus Mk II Paint"]]
        self.assertEqual(node("return shPaints(" + json.dumps(L) + ",'Gladius')"), [["Default", "Factory Paint"], ["Paint_A", "Gladius Dunlevy"], ["Paint_B", "Solar Winds"], ["Paint_C", "Zeus Mk II"]])

    def test_skin_names(self):
        L = [["r", "P4-AR Rifle"], ["b", 'P4-AR "Tripwire" Rifle'], ["c", "P4AR Akuma Rifle"], ["d", "P4-AR Rifle"], ["e", "P4-AR 'Boneyard' Rifle"], ["f", 'P4-AR "Tripwire" Rifle']]
        self.assertEqual(node("return shSkins(" + json.dumps(L) + ")"), [["r", "Standard"], ["c", "Akuma"], ["e", "Boneyard"], ["b", "Tripwire"]])
        self.assertEqual(node("return shSkins(" + json.dumps(L) + ",'f')")[3], ["f", "Tripwire"])
        self.assertEqual(node("return shSkins(" + json.dumps(L) + ",'d')")[0], ["d", "Standard"])
        self.assertEqual(node("return shSkins([])"), [])

    def test_guns_of_a_loadout(self):
        self.assertEqual(node("return shGuns([['a','x'],['b','y'],['c','z']],{b:{c:'new'},c:{c:''}})"), {"a": "x", "b": "new", "c": ""})


if __name__ == "__main__":
    unittest.main()
