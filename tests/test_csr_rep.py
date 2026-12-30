"""The Reputation page: a faction once, its two kinds of rep beside it, and every link opens the right one."""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_pages  # noqa: E402
import test_csr_bp  # noqa: E402

FACS = {"Fox": ["Applicant", "Junior", 500], "Fox (Security)": ["Applicant", "Trainee", 1], "Wind": ["Trainee", "Rookie", 200], "Wind (Standing)": ["Applicant", "Junior", 350], "Solo": ["Neutral", "Friend", 100]}


def plan(have, entry=()):
    out = {}
    for f, (a, b, need) in FACS.items():
        h = have.get(f, 0)
        out[f] = {"have": h, "done": 1 if h else 0, "now": b if h >= need else a, "next": None if h >= need else b, "need": None if h >= need else need, "gap": need - h, "runs": [], "from": []}
        if f in entry:
            out[f].update(entry=dict(rep=h, at="2026-12-30", **entry[f]), source="entry")
    return out


@unittest.skipUnless(test_csr_bp.NODE, "node not installed")
class Rep(unittest.TestCase):
    js = test_csr_bp.Page.js

    def page(self, have, body="", entry=(), f=None):
        pre = ("const R=%s,F=%s;DATA.missions.factions=Object.fromEntries(Object.entries(F).map(([k,[a,b,n]])=>[k,{l:[[a,0],[b,n]]}]));DATA.csr={stand:Object.fromEntries(Object.keys(F).map(k=>[k,F[k].length?[[F[k][0],0,1,[]],[F[k][1],F[k][2],2,[]]]:[]]))};"
               "ACC.csr.plan.rep=R;ACC.csr.plan.counted=[1,1];globalThis.PIC_OFF=false;globalThis.icon=()=>'';globalThis.payAny=()=>false;globalThis.CSS={escape:x=>x};globalThis.dayLong=d=>d;Object.assign($('#content'),{querySelectorAll:()=>[],querySelector:()=>null});"
               "section='reputation';REP.f=%s;const draw=()=>{secReputation();return EL['#content'].innerHTML};" % (json.dumps(plan(have, entry)), json.dumps(FACS), json.dumps(f)))
        return self.js(pre + (body or "return draw()"))

    coins = staticmethod(lambda h: re.findall(r'data-facsel="([^"]+)"', h))
    kinds = staticmethod(lambda h: re.findall(r'data-repkind="([^"]+)" aria-pressed="(\w+)"', h))

    def test_every_faction_stands_once(self):
        h = self.page({"Fox": 370, "Wind (Standing)": 100, "Solo": 20})
        self.assertEqual(self.coins(h), ["Fox", "Solo", "Wind (Standing)"])      # by name
        t = re.sub(r"<[^>]+>", "|", h)
        self.assertIn("+ Security", t)
        self.assertIn("+ Hauling", t)
        self.assertIn("Two Kinds of Rep", t)

    def test_the_coin_shows_the_kind_that_is_nearest(self):
        h = self.page({"Fox": 100, "Wind": 20, "Wind (Standing)": 300})
        self.assertEqual(self.coins(h), ["Fox", "Wind (Standing)"])

    def test_sort_by(self):
        have = {"Fox": 100, "Wind": 20, "Wind (Standing)": 300}
        order = lambda by, **k: self.coins(self.page(have, "REP.by=%s;%sreturn draw()" % (json.dumps(by), "REP.all=true;" if k else "")))
        self.assertEqual(order("next"), ["Wind (Standing)", "Fox"])
        self.assertEqual(order("rep"), ["Wind (Standing)", "Fox"])
        self.assertEqual(order("name", all=1), ["Fox", "Solo", "Wind (Standing)"])      # one alphabet, with and without rep
        self.assertEqual(order("next", all=1), ["Wind (Standing)", "Fox", "Solo"])
        self.assertEqual(order("broken"), ["Fox", "Wind (Standing)"])
        h = self.page(have)
        self.assertEqual(re.findall(r'data-repby="(\w+)" class="(\w*)" aria-pressed="\w+">([^<]+)', h[h.index("<h2>Factions"):]), [("name", "on", "Name"), ("next", "", "Next Rank"), ("rep", "", "Rep")])      # in the box it sorts
        self.assertNotIn("Nearest to the Next Standing", h)
        self.assertEqual(self.page({"Wind": 20}, "secReputation();return REP.f"), "Wind")      # opens on one with rep, whatever the order

    def test_the_kinds_have_names(self):
        got = self.page({"Fox": 370}, "secReputation();return [repKinds('Wind (Standing)').map(repKind),repKinds('Fox').map(repKind),repKinds('Solo').map(repKind)]")
        self.assertEqual(got, [["Hauling", "Standing"], ["Standing", "Security"], ["Standing"]])

    def test_a_link_opens_its_kind(self):
        h = self.page({"Fox": 370}, f="Fox (Security)")
        self.assertEqual(self.kinds(h), [("Fox", "false"), ("Fox (Security)", "true")])
        self.assertIn("Rep to Trainee", h)
        self.assertIn("1 More Without Rep".replace("1", "2"), h)      # you look at one with rep: the others stay folded

    def test_the_heads_name_the_kind_only_where_there_are_two(self):
        head = lambda h, t: re.search(r"<h2>%s</h2><span>([^<]*)</span>" % t, h)
        two, one = self.page({"Fox": 370}, f="Fox (Security)"), self.page({"Solo": 20})
        for t in ("What Each Rank Opens", "Most Rep per Run, Available"):
            self.assertEqual(head(two, t)[1], "Security", t)
            self.assertFalse(head(one, t) and head(one, t)[1], t)

    def test_a_step_is_a_rank(self):
        t = re.sub(r"<[^>]+>", "|", self.page({"Solo": 20}))
        self.assertIn("|Rank|", t)
        self.assertEqual(t.count("Standing"), 1)      # only the name of the kind

    def test_one_without_rep_unfolds_the_others(self):
        self.assertEqual(len(self.coins(self.page({"Fox": 370}, f="Wind"))), 3)

    def test_a_new_player(self):
        h = self.page({})
        self.assertEqual(len(self.coins(h)), 3)
        self.assertIn("No Rep Yet", h)
        self.assertNotRegex(re.sub(r"<[^>]+>", " ", h), r"undefined|NaN|null")

    def test_the_line_on_top(self):
        self.assertIn("<b>Minimum Rep</b>, Counted From Your Logs", self.page({"Fox": 370}))
        h = self.page({"Fox": 370}, entry={"Fox": {"read": True}})
        self.assertIn("<b>Your Rep</b>, Read From mobiGlas on Dec 30, 2026", h)
        self.assertIn("'<span>Read Rep<span class=\"rp-w\"> From mobiGlas</span></span>'", sc_csr_pages.PAGES_JS)      # a page opened as a file has no button
        self.assertNotIn("Your Rep</b>, Read", self.page({"Fox": 370}, entry={"Fox": {}}))      # typed by hand, not read

    def test_typing_belongs_to_one_kind(self):
        h = self.page({"Fox": 370}, "REP.edit='Fox (Security)';return draw()", f="Fox")
        self.assertEqual(re.findall(r'data-repform="([^"]+)"', h), ["Fox (Security)"])
        self.assertNotIn('data-repform', self.page({"Fox": 370}, "REP.edit='Wind';return draw()", f="Fox"))

    def test_a_contract_leads_to_the_kind_it_needs(self):
        got = self.page({}, "MIS[0]=['x','Bounty','Fox',0,'Applicant',0,50,[['Fox (Security)',50]],true,['Nyx'],'',{also:[['Fox (Security)','Trainee',1]]}];MIS[1]=['y','Pay','Fox',0,'Applicant',0,50,[['Fox (Security)',50]],true,['Nyx'],''];return [repWay(0,'Fox'),repWay(1,'Fox'),repWay(1,'Solo')]")
        self.assertEqual(got[0], "Fox (Security)")
        self.assertEqual(got[2], "Solo")


if __name__ == "__main__":
    unittest.main()
