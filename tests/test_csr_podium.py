"""The podium of the Overview: gaps and sizes for every kind of ship, names, missing pictures."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_pages  # noqa: E402

NODE = shutil.which("node")
JS = sc_csr_pages.PAGES_JS
PODIUM = JS[JS.index("// ---- the podium:"):JS.index("// nothing played yet")]
# a digit is .6 wide and .7 high, letters are .5 wide
STUB = r"""
const esc=s=>String(s), attrEsc=esc, fmt=n=>Number(n).toLocaleString('en-US'), hrs=h=>h>=10?fmt(Math.round(h)):h.toFixed(1), SIL={ship:'M0 0'}, PIC_OFF=false;
const picSrc=(k,c)=>'/pic/'+c, LIST=[1,2]; let shipsOf=()=>({list:LIST});
const document={querySelector:()=>null,createElement:()=>({getContext:()=>({font:'',measureText(t){ const z=+/(\d[\d.]*)px/.exec(this.font)[1], big=this.font.startsWith('700');
  return {width:t.length*z*.5,actualBoundingBoxLeft:0,actualBoundingBoxRight:t.length*z*(big?.6:.5),actualBoundingBoxAscent:z*.7}; }})})};
"""


def node(expr):
    r = subprocess.run([NODE, "-e", STUB + PODIUM + "\nprocess.stdout.write(JSON.stringify(" + expr + "))"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "needs node")
class Plan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sizes = [(1673, 612, 17.2), (1276, 539, 15), (1190, 440, 13.8), (2260, 850, 22.3), (738, 417, 15), (560, 316, 15)]
        cls.plans = node("""(()=>{ const out=[], A=[.5,.84,1.17,1.9,2.5,3.4], N=['9','81','703','1,204'], size=(t,z)=>[t.length*z*.6,z*.7,0];
          for(const [w,h,rem] of %s) for(const a of A) for(const b of A) for(const c of A) for(const t of N) for(const m of [1,2,3]){ if(m<3&&c!==A[0]||m<2&&b!==A[0]) continue;
            const S=[{ar:a,t},{ar:b,t:N[1]},{ar:c,t:N[0]}].slice(0,m); out.push({w,h,rem,m,t,ar:[a,b,c],p:podPlan(w,h,rem,S,size)}); }
          return out; })()""" % json.dumps(cls.sizes))

    def each(self):
        for q in self.plans:
            yield q, q["p"]["first"], q["p"]["side"]

    def test_the_gap_comes_first(self):
        for q, f, side in self.each():
            for j, s in enumerate(side):
                gap = (s["x"] - s["w"] / 2) - (f["x"] + f["w"] / 2) if j else (f["x"] - f["w"] / 2) - (s["x"] + s["w"] / 2)
                self.assertGreaterEqual(gap, q["w"] * .055 - .01, q)

    def test_the_first_stands_in_front_of_its_number(self):
        for q, f, _ in self.each():
            self.assertLessEqual(f["y"], f["ny"] + f["z"] * .7 * .81, q)

    def test_the_same_padding_left_and_right(self):
        for q, f, side in self.each():
            out = [s["x"] - s["slot"] / 2 if not j else q["w"] - s["x"] - s["slot"] / 2 for j, s in enumerate(side)]
            for o in out:
                self.assertGreaterEqual(o, q["w"] * .05 - .01, q)
                self.assertAlmostEqual(o, out[0], places=3)

    def test_nothing_leaves_the_card(self):
        for q, f, side in self.each():
            for s in [f, *side]:
                self.assertGreaterEqual(s["x"] - s["w"] / 2, 0, q)
                self.assertLessEqual(s["x"] + s["w"] / 2, q["w"], q)
                self.assertGreaterEqual(s["y"], 0, q)
                self.assertLessEqual(s["y"] + s["h"], q["h"], q)
                self.assertGreaterEqual(s["ny"], 0, q)

    def test_first_is_largest_then_second_then_third(self):
        for q, f, side in self.each():
            area = [s["w"] * s["h"] for s in [f, *side]]
            for a, b, k in zip(area, area[1:], (3, 1.6)):
                self.assertGreaterEqual(a, b * k * .8, q)       # the first may give up to 10 % of its width

    def test_the_first_gives_way_last(self):
        for q, f, _ in self.each():
            if q["m"] > 1:
                alone = [p for p in self.plans if p["m"] == 1 and (p["w"], p["t"], p["ar"][0]) == (q["w"], q["t"], q["ar"][0])][0]["p"]["first"]
                self.assertGreater(f["w"] / alone["w"], .79, q)
            self.assertLessEqual(abs(f["x"] - q["w"] / 2), q["w"] * .025 + .01, q)

    def test_with_two_the_first_stays_in_the_center(self):
        for q, f, _ in self.each():
            if q["m"] < 3:
                self.assertAlmostEqual(f["x"], q["w"] / 2)

    def test_both_gaps_are_the_same_where_the_first_can_move(self):
        for q, f, side in self.each():
            if len(side) == 2 and abs(f["x"] - q["w"] / 2) < q["w"] * .0249:
                l, r = side
                self.assertAlmostEqual(f["x"] - l["x"] - l["slot"] / 2, r["x"] - f["x"] - r["slot"] / 2, places=3)


@unittest.skipUnless(NODE, "needs node")
class Drawing(unittest.TestCase):
    def draw(self, ships, w=1673, h=612, rem=17.2, ink="{x:0,y:0,w:1,h:1,r:2.4}", hours=703):
        return node("(()=>{ const top=%s.map(([n,h])=>[{n,c:n},h]); POD={top,src:top.map(t=>'/pic/'+t[0].c)}; POD.src.forEach(s=>POD_INK.set(s,%s)); return podSvg(%s,%s,%s,top,%s)[0]; })()"
                    % (json.dumps(ships), ink, w, h, rem, hours))

    def test_all_hours_in_the_center_and_every_ship_opens(self):
        s = self.draw([["Centaurus", 81.2], ["M80", 80], ["Idris-P", 47]])
        for t in (">703</text>", ">80</text>", ">47</text>", "81 h, Most Flown", 'data-ship="Centaurus"', 'data-ship="M80"', 'data-ship="Idris-P"'):
            self.assertIn(t, s)
        self.assertNotIn(">81</text>", s)
        self.assertEqual(s.count('class="n b"'), 2)
        self.assertEqual(s.count("<image "), 3)
        self.assertLess(s.index('data-ship="M80"'), s.index('data-ship="Centaurus"'))      # the first stands in front

    def test_the_length_stands_under_the_first(self):
        s = node("(()=>{ const top=[[{n:'A',c:'A',size:[82.14,1,1]},9],[{n:'B',c:'B',size:[31.9,1,1]},8]]; POD={top,src:['a','b']}; return podSvg(1673,612,17.2,top,17)[0]; })()")
        self.assertIn(">82.1 m</text>", s)
        self.assertNotIn("31.9 m", s)

    def test_less_than_an_hour_is_one(self):
        s = self.draw([["Pisces", .3]], hours=.3)
        self.assertIn(">1</text>", s)
        self.assertIn("0.3 h", s)

    def test_missing_pictures_get_the_plain_shape(self):
        s = self.draw([["Centaurus", 81], ["M80", 80]], ink="null")
        self.assertEqual((s.count("<image "), s.count('class="miss"')), (0, 2))

    def test_hours_but_no_ship(self):
        s = self.draw([])
        self.assertIn(">703</text>", s)
        self.assertNotIn("data-ship", s)

    def test_long_names_get_two_lines_on_both_sides(self):
        s = self.draw([["Constellation Mk V Centaurus", 1204], ["Constellation Mk IV Phoenix", 1080], ["M80", 1002]], 1276, 539, 15)
        self.assertIn(">1,080 h</text>", s)
        self.assertIn(">1,002 h</text>", s)
        self.assertNotIn("\u2026", s)

    def test_a_narrow_window_breaks_the_name(self):
        s = self.draw([["Asgard", 117], ["Corsair", 87], ["Constellation Mk V Centaurus", 81]], 742, 419, 15)
        self.assertIn(">Constellation</text>", s)
        self.assertIn(">Mk V Centaurus</text>", s)
        self.assertNotIn("\u2026", s)

    def test_a_failed_picture_is_tried_again(self):
        out = node("""(()=>{ const W=[]; let tries=0; globalThis.setTimeout=(f,t)=>W.push([f,t]); const all=[];
          globalThis.Image=class{ set src(v){ tries++; this.onerror(); } }; podMeasure('/pic/a'); const lost=POD_INK.get('/pic/a')===null;
          while(W.length){ const [f,t]=W.shift(); all.push(t); f(); } return {lost,all,tries}; })()""")
        self.assertEqual(out, {"lost": True, "all": [400, 2500, 9000], "tries": 4})

    def test_names_are_escaped_in_the_page(self):
        self.assertIn("${esc(n)}", PODIUM)
        self.assertIn("esc(up)", PODIUM)
        self.assertIn('data-ship="${attrEsc(g.s.n)}"', PODIUM)

    def test_on_a_phone_the_names_do_not_meet(self):
        """the two at the sides end above the line of the first one"""
        r = self.draw([("Galaxy", 18), ("Corsair", 9.8), ("Zeus Mk II ES", 9)], w=290, h=290, rem=16)
        ys = {m[1]: float(m[0]) for m in re.findall(r'y="([\d.]+)" text-anchor="middle"[^>]*>([^<]+)', r)}
        first = next(y for n, y in ys.items() if n.startswith("Galaxy"))
        self.assertLess(max(y for n, y in ys.items() if n.endswith(" h") or n.startswith(("Corsair", "Zeus"))), first - 16)


if __name__ == "__main__":
    unittest.main()
